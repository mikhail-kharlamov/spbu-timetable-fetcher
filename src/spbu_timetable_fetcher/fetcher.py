from __future__ import annotations

import re
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import date
from typing import Callable

from bs4 import BeautifulSoup


class SpbuTimetableError(RuntimeError):
    pass


class NotFoundError(SpbuTimetableError):
    pass


@dataclass(frozen=True)
class StudyProgramYear:
    field_alias: str
    program_name: str
    admission_year: int
    study_program_id: int


@dataclass(frozen=True)
class StudentGroup:
    group_id: int
    name: str
    study_mode: str


@dataclass(frozen=True)
class TimetableEventPattern:
    weekday: int
    start_time: str
    end_time: str
    subject: str
    location: str
    educators: list[str]
    date_start: date
    date_end: date
    occurrence_count: int


@dataclass(frozen=True)
class SemesterTimetable:
    field_alias: str
    program_name: str
    admission_year: int
    group_name: str
    semester_start: date | None
    semester_end: date | None
    events: list[TimetableEventPattern]


Fetcher = Callable[[str], str]


class SpbuTimetableClient:
    def __init__(
        self,
        base_url: str = "https://timetable.spbu.ru",
        fetcher: Fetcher | None = None,
        timeout_seconds: int = 30,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds
        self._fetcher = fetcher or self._default_fetch

    def find_study_program_year(
        self,
        field_alias: str,
        program_name: str,
        admission_year: int,
    ) -> StudyProgramYear:
        soup = self._soup_for_path(f"/{field_alias}")
        wanted_name = _norm(program_name)

        for row in soup.select("li.common-list-item.row"):
            program_node = row.select_one("div.col-sm-5")
            if program_node is None:
                continue

            page_program_name = _clean(program_node.get_text(" ", strip=True))
            if _norm(page_program_name) != wanted_name:
                continue

            for link in row.select("a[href*='/StudyProgram/']"):
                year_text = _clean(link.get_text(" ", strip=True))
                if not year_text.isdigit() or int(year_text) != admission_year:
                    continue

                match = re.search(r"/StudyProgram/(\d+)", link.get("href", ""))
                if match is None:
                    continue

                return StudyProgramYear(
                    field_alias=field_alias,
                    program_name=page_program_name,
                    admission_year=admission_year,
                    study_program_id=int(match.group(1)),
                )

        raise NotFoundError(
            f"Program '{program_name}' with admission year {admission_year} not found in field '{field_alias}'."
        )

    def fetch_current_semester_timetable(
        self,
        field_alias: str,
        program_name: str,
        admission_year: int,
        group_name: str | None = None,
    ) -> SemesterTimetable:
        study_program = self.find_study_program_year(
            field_alias=field_alias,
            program_name=program_name,
            admission_year=admission_year,
        )

        groups = self._fetch_current_groups(study_program)
        group = self._select_group(groups, group_name)

        semester_soup = self._soup_for_path(
            f"/{field_alias}/StudentGroupEvents/Semester/{group.group_id}"
        )
        semester_start, semester_end = _parse_semester_range(semester_soup)

        return SemesterTimetable(
            field_alias=field_alias,
            program_name=study_program.program_name,
            admission_year=admission_year,
            group_name=group.name,
            semester_start=semester_start,
            semester_end=semester_end,
            events=_parse_semester_events(semester_soup, semester_start, semester_end),
        )

    def _fetch_current_groups(self, study_program: StudyProgramYear) -> list[StudentGroup]:
        soup = self._soup_for_path(
            f"/{study_program.field_alias}/StudyProgram/{study_program.study_program_id}"
        )

        groups_section = soup.select_one("#studentGroupsForCurrentYear")
        if groups_section is None:
            raise NotFoundError(
                "Current academic year groups section is missing for this study program page."
            )

        groups: list[StudentGroup] = []
        for tile in groups_section.select("div.tile"):
            onclick = tile.get("onclick", "")
            match = re.search(r"StudentGroupEvents/Primary/(\d+)", onclick)
            if match is None:
                continue

            name = _clean((tile.select_one("div.col-sm-4") or tile).get_text(" ", strip=True))
            mode_node = tile.select_one("div.col-sm-3")
            mode = _clean(mode_node.get_text(" ", strip=True)) if mode_node else ""
            groups.append(StudentGroup(group_id=int(match.group(1)), name=name, study_mode=mode))

        if not groups:
            raise NotFoundError("No groups found for current academic year.")

        return groups

    def _select_group(self, groups: list[StudentGroup], group_name: str | None) -> StudentGroup:
        if group_name is None:
            return groups[0]

        wanted = _norm(group_name)
        for group in groups:
            if _norm(group.name) == wanted:
                return group

        raise NotFoundError(f"Group '{group_name}' not found among current groups.")

    def _soup_for_path(self, path: str) -> BeautifulSoup:
        url = _join_url(self.base_url, path)
        return BeautifulSoup(self._fetcher(url), "html.parser")

    def _default_fetch(self, url: str) -> str:
        request = urllib.request.Request(url=url, headers={"User-Agent": "spbu-timetable-fetcher/0.1"})
        with urllib.request.urlopen(request, timeout=self.timeout_seconds) as response:
            return response.read().decode("utf-8", errors="replace")


def _parse_semester_events(
    soup: BeautifulSoup,
    semester_start: date | None,
    semester_end: date | None,
) -> list[TimetableEventPattern]:
    results: list[TimetableEventPattern] = []

    for panel in soup.select("div.panel-group.stats-panels > div.panel.panel-default"):
        heading = panel.select_one("div.panel-heading h4.panel-title")
        if heading is None:
            continue

        weekday = _weekday_number(_clean(heading.get_text(" ", strip=True)))
        if weekday is None:
            continue

        for item in panel.select("ul > li.common-list-item.row"):
            time_start, time_end = _extract_time(item)
            if time_start is None or time_end is None:
                continue

            range_start, range_end, count = _extract_occurrence_range(
                item,
                semester_start=semester_start,
                semester_end=semester_end,
            )
            if range_start is None or range_end is None or count is None:
                continue

            subject_node = item.select_one(".studyevent-subject .moreinfo")
            subject = _clean(subject_node.get_text(" ", strip=True)) if subject_node else ""

            location_node = item.select_one(".studyevent-locations [data-address]")
            location = _clean(location_node.get("data-address", "")) if location_node else ""

            educators = [
                _clean(node.get_text(" ", strip=True))
                for node in item.select(".studyevent-educators a")
                if _clean(node.get_text(" ", strip=True))
            ]

            results.append(
                TimetableEventPattern(
                    weekday=weekday,
                    start_time=time_start,
                    end_time=time_end,
                    subject=subject,
                    location=location,
                    educators=educators,
                    date_start=range_start,
                    date_end=range_end,
                    occurrence_count=count,
                )
            )

    return results


def _parse_semester_range(soup: BeautifulSoup) -> tuple[date | None, date | None]:
    node = soup.select_one("#timetable-week-navigator-chosen-week")
    if node is None:
        return None, None

    text = _clean(node.get_text(" ", strip=True))
    parts = [part.strip() for part in text.split("-")]
    if len(parts) < 2:
        return None, None

    left = _parse_natural_date(parts[0])
    right = _parse_natural_date(parts[1])
    return left, right


def _extract_time(item: BeautifulSoup) -> tuple[str | None, str | None]:
    for node in item.select(".studyevent-datetime .moreinfo"):
        text = _clean(node.get_text(" ", strip=True))
        match = re.search(r"(\d{2}:\d{2})\s*[–-]\s*(\d{2}:\d{2})", text)
        if match:
            return match.group(1), match.group(2)
    return None, None


def _extract_occurrence_range(
    item: BeautifulSoup,
    semester_start: date | None,
    semester_end: date | None,
) -> tuple[date | None, date | None, int | None]:
    for node in item.select(".studyevent-datetime .moreinfo"):
        text = _clean(node.get_text(" ", strip=True))
        match = re.search(r"(\d{2}\.\d{2})\s*[–-]\s*(\d{2}\.\d{2})\s*\((\d+)\)", text)
        if match is None:
            continue

        start = _parse_day_month(match.group(1), semester_start, semester_end)
        end = _parse_day_month(match.group(2), semester_start, semester_end)
        return start, end, int(match.group(3))

    return None, None, None


def _parse_day_month(
    value: str,
    semester_start: date | None,
    semester_end: date | None,
) -> date | None:
    day, month = value.split(".")
    day_num = int(day)
    month_num = int(month)

    if semester_start and semester_end:
        candidates = [semester_start.year, semester_end.year]
    elif semester_start:
        candidates = [semester_start.year]
    elif semester_end:
        candidates = [semester_end.year]
    else:
        candidates = [date.today().year]

    for year in candidates:
        try:
            candidate = date(year, month_num, day_num)
        except ValueError:
            continue

        if semester_start and semester_end and semester_start <= candidate <= semester_end:
            return candidate

        if not semester_start and not semester_end:
            return candidate

    # Fallback for cross-year terms if direct matching failed.
    for year in sorted(set(candidates + [min(candidates) - 1, max(candidates) + 1])):
        try:
            return date(year, month_num, day_num)
        except ValueError:
            continue
    return None


def _weekday_number(value: str) -> int | None:
    mapping = {
        "monday": 0,
        "tuesday": 1,
        "wednesday": 2,
        "thursday": 3,
        "friday": 4,
        "saturday": 5,
        "sunday": 6,
        "понедельник": 0,
        "вторник": 1,
        "среда": 2,
        "четверг": 3,
        "пятница": 4,
        "суббота": 5,
        "воскресенье": 6,
    }
    return mapping.get(_norm(value))


def _parse_natural_date(value: str) -> date | None:
    value = _clean(value)

    numeric = re.search(r"(\d{2})\.(\d{2})\.(\d{4})", value)
    if numeric:
        return date(int(numeric.group(3)), int(numeric.group(2)), int(numeric.group(1)))

    match = re.search(r"(\d{1,2})\s+([A-Za-zА-Яа-яЁё]+)\s+(\d{4})", value)
    if not match:
        return None

    months = {
        "january": 1,
        "february": 2,
        "march": 3,
        "april": 4,
        "may": 5,
        "june": 6,
        "july": 7,
        "august": 8,
        "september": 9,
        "october": 10,
        "november": 11,
        "december": 12,
        "января": 1,
        "февраля": 2,
        "марта": 3,
        "апреля": 4,
        "мая": 5,
        "июня": 6,
        "июля": 7,
        "августа": 8,
        "сентября": 9,
        "октября": 10,
        "ноября": 11,
        "декабря": 12,
    }

    month = months.get(_norm(match.group(2)))
    if month is None:
        return None

    return date(int(match.group(3)), month, int(match.group(1)))


def _join_url(base_url: str, path: str) -> str:
    return urllib.parse.urljoin(base_url + "/", path.lstrip("/"))


def _clean(value: str) -> str:
    return " ".join(value.split())


def _norm(value: str) -> str:
    return _clean(value).strip().lower()
