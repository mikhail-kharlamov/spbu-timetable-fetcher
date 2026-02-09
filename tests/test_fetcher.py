from datetime import date

import pytest

from spbu_timetable_fetcher.fetcher import SpbuTimetableClient


FIELD_HTML = """
<html><body>
<ul>
  <li class="common-list-item row">
    <div class="col-sm-5">Mathematics and Computer Science</div>
    <div class="col-sm-1"><a href="/MATH/StudyProgram/16374">2024</a></div>
    <div class="col-sm-1"><a href="/MATH/StudyProgram/17201">2025</a></div>
  </li>
</ul>
</body></html>
"""

STUDY_PROGRAM_HTML = """
<html><body>
<h2>Educational programme Mathematics and Computer Science</h2>
<h3>2024 year of admission</h3>
<div class="panel-group" id="accordion">
  <div class="panel panel-default">
    <div class="panel-heading"><h4 class="panel-title">
      <a href="#studentGroupsForCurrentYear">Current academic year 2025-2026</a>
    </h4></div>
    <ul id="studentGroupsForCurrentYear" class="panel-collapse nopadding nomargin">
      <li class="common-list-item row">
        <div class="tile" onclick="window.location.href='/MATH/StudentGroupEvents/Primary/428528'">
          <div class="col-sm-4">24.Б31-мм</div>
          <div class="col-sm-3">full-time studies</div>
        </div>
      </li>
    </ul>
  </div>
</div>
</body></html>
"""

SEMESTER_HTML = """
<html><body>
<div id="timetable-week-navigator-chosen-week">
  1 February 2026 - 31 August 2026
</div>
<div class="panel-group stats-panels" id="accordion">
  <div class="panel panel-default">
    <div class="panel-heading"><h4 class="panel-title">Monday</h4></div>
    <ul class="panel-collapse nopadding nomargin">
      <li class="common-list-item row">
        <div class="col-sm-2 studyevent-datetime">
          <span class="moreinfo">09:30–11:05</span>
          <span class="moreinfo">16.02–25.05 (15)</span>
        </div>
        <div class="col-sm-4 studyevent-subject"><span class="moreinfo">Geometry and Topology, lecture</span></div>
        <div class="col-sm-3 studyevent-locations"><div data-address="Universitetskiy prospekt 28, letter B, 2503"></div></div>
        <div class="col-sm-3 studyevent-educators"><a>Nikanorova M.</a></div>
      </li>
    </ul>
  </div>
  <div class="panel panel-default">
    <div class="panel-heading"><h4 class="panel-title">Понедельник</h4></div>
    <ul class="panel-collapse nopadding nomargin">
      <li class="common-list-item row">
        <div class="col-sm-2 studyevent-datetime">
          <span class="moreinfo">11:15–12:50</span>
          <span class="moreinfo">17.02–26.05 (14)</span>
        </div>
        <div class="col-sm-4 studyevent-subject"><span class="moreinfo">Алгебра, практическое занятие</span></div>
      </li>
    </ul>
  </div>
</div>
</body></html>
"""


@pytest.fixture
def fake_fetch():
    pages = {
        "https://timetable.spbu.ru/MATH": FIELD_HTML,
        "https://timetable.spbu.ru/MATH/StudyProgram/16374": STUDY_PROGRAM_HTML,
        "https://timetable.spbu.ru/MATH/StudentGroupEvents/Semester/428528": SEMESTER_HTML,
    }

    def _fetch(url: str) -> str:
        return pages[url]

    return _fetch


def test_find_study_program_year(fake_fetch):
    client = SpbuTimetableClient(fetcher=fake_fetch)

    study_program = client.find_study_program_year(
        field_alias="MATH",
        program_name="Mathematics and Computer Science",
        admission_year=2024,
    )

    assert study_program.program_name == "Mathematics and Computer Science"
    assert study_program.admission_year == 2024
    assert study_program.study_program_id == 16374


def test_fetch_current_semester_for_program_year(fake_fetch):
    client = SpbuTimetableClient(fetcher=fake_fetch)

    result = client.fetch_current_semester_timetable(
        field_alias="MATH",
        program_name="Mathematics and Computer Science",
        admission_year=2024,
    )

    assert result.group_name == "24.Б31-мм"
    assert result.semester_start == date(2026, 2, 1)
    assert result.semester_end == date(2026, 8, 31)
    assert len(result.events) == 2

    first = result.events[0]
    assert first.weekday == 0
    assert first.start_time == "09:30"
    assert first.end_time == "11:05"
    assert first.subject == "Geometry and Topology, lecture"
    assert first.location == "Universitetskiy prospekt 28, letter B, 2503"
    assert first.educators == ["Nikanorova M."]
    assert first.date_start == date(2026, 2, 16)
    assert first.date_end == date(2026, 5, 25)
    assert first.occurrence_count == 15

    second = result.events[1]
    assert second.weekday == 0
    assert second.subject == "Алгебра, практическое занятие"
    assert second.date_start == date(2026, 2, 17)
    assert second.date_end == date(2026, 5, 26)
    assert second.occurrence_count == 14
