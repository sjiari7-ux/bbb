# Optional cleanup archive

This folder contains two legacy Python files that are **not used by the current application**:

- `economic_live.py.txt` — an older standalone helper for company contribution and transaction samples. The current `economy_intelligence.py` engine performs the active company and employee calculations.
- `test_economic_live.py.txt` — tests for that retired helper. Its current equivalents are covered by `test_economy_intelligence.py`.

Both files were converted to `.txt` so Python and pytest will not import or discover them while they are parked here. They are not required by `fetch_data.py`, `index.html`, or the GitHub Actions workflow.

**Safe one-step cleanup:** after downloading and checking the project, you can delete this entire `OPTIONAL_DELETE_AFTER_REVIEW` folder from the repository. Do not delete other JSON, SQLite, Python, test, workflow, or HTML files based on size alone; they are part of the active application, data pipeline, tests, or project documentation.

The historical `UPDATE_10_REPORT.md` is intentionally retained as a record of the earlier milestone.
