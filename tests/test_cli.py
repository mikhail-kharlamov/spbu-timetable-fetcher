import json
from datetime import date

from spbu_timetable_fetcher.fetcher import SemesterTimetable, TimetableEventPattern


def _sample_result() -> SemesterTimetable:
    return SemesterTimetable(
        field_alias="MATH",
        program_name="Mathematics and Computer Science",
        admission_year=2024,
        group_name="24.Б31-мм",
        semester_start=date(2026, 2, 1),
        semester_end=date(2026, 8, 31),
        events=[
            TimetableEventPattern(
                weekday=0,
                start_time="09:30",
                end_time="11:05",
                subject="Geometry and Topology, lecture",
                location="Universitetskiy prospekt 28, letter B, 2503",
                educators=["Nikanorova M."],
                date_start=date(2026, 2, 16),
                date_end=date(2026, 5, 25),
                occurrence_count=15,
            )
        ],
    )


def test_cli_fetch_semester_to_stdout(monkeypatch, capsys):
    from spbu_timetable_fetcher import cli

    class FakeClient:
        def __init__(self, **kwargs):
            self.kwargs = kwargs

        def fetch_current_semester_timetable(self, **kwargs):
            return _sample_result()

    monkeypatch.setattr(cli, "SpbuTimetableClient", FakeClient)

    code = cli.main(
        [
            "fetch-semester",
            "--field-alias",
            "MATH",
            "--program-name",
            "Mathematics and Computer Science",
            "--admission-year",
            "2024",
        ]
    )

    assert code == 0
    out = capsys.readouterr().out
    payload = json.loads(out)
    assert payload["group_name"] == "24.Б31-мм"
    assert payload["events"][0]["subject"] == "Geometry and Topology, lecture"


def test_cli_fetch_semester_to_file(monkeypatch, tmp_path):
    from spbu_timetable_fetcher import cli

    class FakeClient:
        def __init__(self, **kwargs):
            self.kwargs = kwargs

        def fetch_current_semester_timetable(self, **kwargs):
            return _sample_result()

    monkeypatch.setattr(cli, "SpbuTimetableClient", FakeClient)

    output_path = tmp_path / "timetable.json"
    code = cli.main(
        [
            "fetch-semester",
            "--field-alias",
            "MATH",
            "--program-name",
            "Mathematics and Computer Science",
            "--admission-year",
            "2024",
            "--output",
            str(output_path),
        ]
    )

    assert code == 0
    payload = json.loads(output_path.read_text(encoding="utf-8"))
    assert payload["semester_start"] == "2026-02-01"


def test_cli_not_found_returns_error_code(monkeypatch, capsys):
    from spbu_timetable_fetcher import cli

    class FakeClient:
        def __init__(self, **kwargs):
            self.kwargs = kwargs

        def fetch_current_semester_timetable(self, **kwargs):
            raise cli.NotFoundError("nope")

    monkeypatch.setattr(cli, "SpbuTimetableClient", FakeClient)

    code = cli.main(
        [
            "fetch-semester",
            "--field-alias",
            "MATH",
            "--program-name",
            "Mathematics and Computer Science",
            "--admission-year",
            "2024",
        ]
    )

    assert code == 2
    assert "nope" in capsys.readouterr().err
