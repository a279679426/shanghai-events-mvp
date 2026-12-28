# Shanghai Event Collector

[简体中文](README.md) · **English** · [Project details](https://a279679426.github.io/en/shanghai-events-mvp.html)

## How can I deduplicate event listings from HTML files with SQLite?

Normalize public event pages and organizer submissions into a common format. Deduplicate in SQLite and export a review queue as JSON.

## Quick start

Use Python 3.11+ in a virtual environment. Start with a fictional library event. The example makes no requests to event sites.

```sh
python -m pip install -r requirements.txt
python collector.py ingest --source library --html fixtures/library.html --db demo.sqlite
python collector.py export --db demo.sqlite --out demo.json
```

A fresh database should produce one parsed event, one queued for review and zero published. Import the fixture again to check for duplicates.

## Import result

```json
{"source":"library","parsed":1,"queued_for_review":1,"publicly_published":0}
```

## Usage notes

20 tests passed. The fictional input yielded one pending entry and zero publications.

Run `python -m unittest discover -s tests` for the 20-test suite. Check access, display and registration permissions separately for live sources.

## Files and resources

[collector.py](collector.py) · [fixtures/library.html](fixtures/library.html) · [fixtures/submission.json](fixtures/submission.json) · [tests/test_collector.py](tests/test_collector.py) · [Detailed guide (Chinese)](GUIDE.zh-CN.md)
