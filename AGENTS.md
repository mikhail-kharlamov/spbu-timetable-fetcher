# AGENTS.md

## Scope
This file defines working rules for agents in this repository only.

## Project Purpose
- Fetch SPbU timetable data from `https://timetable.spbu.ru`.
- Resolve timetable by: `field_alias + program_name + admission_year (+ optional group_name)`.
- Provide CLI output as JSON for downstream calendar integrations.

## Repository Structure
- `src/spbu_timetable_fetcher/fetcher.py`: core parsing/fetching logic.
- `src/spbu_timetable_fetcher/cli.py`: CLI entrypoint.
- `tests/test_fetcher.py`: fetch/parsing tests.
- `tests/test_cli.py`: CLI tests.
- `spbu-timetable-fetcher`: bash wrapper for local execution.

## Environment
- Python: `>=3.10`.
- Recommended local setup:
  - `python3 -m venv .venv`
  - `source .venv/bin/activate`
  - `pip install -e .`

## Run Commands
- Run CLI via wrapper (from repo root):
  - `./spbu-timetable-fetcher fetch-semester --field-alias MATH --program-name "Mathematics and Computer Science" --admission-year 2024 --output timetable.json`
- Run CLI via module:
  - `PYTHONPATH=src python -m spbu_timetable_fetcher.cli --help`

## Testing
- Run all tests:
  - `. .venv/bin/activate && pytest -q`
- Use TDD for any behavior change:
  - write failing test -> implement minimal fix -> run tests green.

## Code Conventions
- Keep implementation simple and deterministic.
- Prefer explicit parsing over hidden magic.
- Raise `NotFoundError` for user-facing “not found” conditions.
- Keep JSON output stable (field names and ISO dates).

## CLI Contract
- Subcommand: `fetch-semester`
- Required args:
  - `--field-alias`
  - `--program-name`
  - `--admission-year`
- Optional args:
  - `--group-name`
  - `--base-url`
  - `--timeout`
  - `--output`
- Exit codes:
  - `0` success
  - `2` not found/user-resolvable lookup error

## Guardrails
- Do not edit unrelated files.
- Do not introduce destructive git operations.
- Preserve compatibility with current tests unless intentionally changed with updated tests.
