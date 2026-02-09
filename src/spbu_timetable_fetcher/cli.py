from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict, is_dataclass
from datetime import date
from pathlib import Path
from typing import Any

from .fetcher import NotFoundError, SpbuTimetableClient


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.command == "fetch-semester":
        return _run_fetch_semester(args)

    parser.print_help()
    return 1


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="spbu-timetable-fetcher")
    subparsers = parser.add_subparsers(dest="command", required=True)

    fetch_parser = subparsers.add_parser(
        "fetch-semester",
        help="Fetch current semester timetable for a study program and admission year.",
    )
    fetch_parser.add_argument("--field-alias", required=True, help="Field alias, e.g. MATH")
    fetch_parser.add_argument("--program-name", required=True, help="Program name exactly as on SPbU page")
    fetch_parser.add_argument("--admission-year", type=int, required=True, help="Year of admission")
    fetch_parser.add_argument("--group-name", default=None, help="Optional group name override")
    fetch_parser.add_argument("--base-url", default="https://timetable.spbu.ru")
    fetch_parser.add_argument("--timeout", type=int, default=30)
    fetch_parser.add_argument("--output", default=None, help="Path to JSON output file")

    return parser


def _run_fetch_semester(args: argparse.Namespace) -> int:
    client = SpbuTimetableClient(base_url=args.base_url, timeout_seconds=args.timeout)

    try:
        result = client.fetch_current_semester_timetable(
            field_alias=args.field_alias,
            program_name=args.program_name,
            admission_year=args.admission_year,
            group_name=args.group_name,
        )
    except NotFoundError as exc:
        print(str(exc), file=sys.stderr)
        return 2

    payload = _json_ready(result)
    rendered = json.dumps(payload, ensure_ascii=False, indent=2)

    if args.output:
        output_path = Path(args.output)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(rendered + "\n", encoding="utf-8")
    else:
        print(rendered)

    return 0


def _json_ready(value: Any) -> Any:
    if is_dataclass(value):
        return _json_ready(asdict(value))
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, dict):
        return {k: _json_ready(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_json_ready(v) for v in value]
    return value


if __name__ == "__main__":
    raise SystemExit(main())
