# SPbU Timetable Fetcher

Python module for fetching the current semester timetable from [timetable.spbu.ru](https://timetable.spbu.ru).

## Install

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e .
```

## Usage

```python
from spbu_timetable_fetcher.fetcher import SpbuTimetableClient

client = SpbuTimetableClient()
result = client.fetch_current_semester_timetable(
    field_alias="MATH",
    program_name="Mathematics and Computer Science",
    admission_year=2024,
)

print(result.group_name)
for event in result.events:
    print(event.weekday, event.start_time, event.subject)
```

`event.weekday` uses Python weekday numbering (`0=Monday ... 6=Sunday`).

## CLI

```bash
spbu-timetable-fetcher fetch-semester \
  --field-alias MATH \
  --program-name "Mathematics and Computer Science" \
  --admission-year 2024 \
  --output timetable.json
```

Without `--output`, JSON is printed to stdout.
