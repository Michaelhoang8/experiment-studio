# Reproduce and inspect

Use Python 3.11–3.13 and Node 22+ for frontend checks. Commands run from the repository root.

```sh
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: . .venv/bin/activate
python -m pip install -r requirements.txt
python run.py --port 8909
```

First startup imports the three committed gzip files. Subsequent startups validate the existing cache. No remote dataset call, API key or paid service is needed. The database is `data/experiment-studio.db`; `--database path/to/separate.db` chooses a separate local workspace. Original aggregate-lab records remain in the `experiments` table and its API remains available at `/legacy`.

Search **climate**: 233 eligible experiments match at least one package headline. Select source ID `553082bb3734610024bb0000` (the second newest result). It has six packages, 12,141 impressions and 56 clicks. Its headlines are identical but image IDs differ: it is a useful example of why the treatment is a package, not headline text alone. Compare rates, switch to differences, inspect raw source fields, then open Analysis options to change the comparator or confidence level.

Save a retrospective question, revise it, and freeze the saved version. Unsaved edits must be saved before freezing. The exported JSON contains the source/method bindings and complete revision history. A changed revision returns 409; reload the saved specification to review the other edit. Frozen records require a new specification for further changes.

## Checks

```sh
python -m unittest discover -s tests -v
node --test
python check_js.py
python scripts/qualify_lifecycle.py
python scripts/build_archive.py
python scripts/verify_archive.py
python scripts/verify_sql.py
python scripts/qualify_analysis.py --output runtime/reproduced-cases.json.gz
python scripts/verify_archive.py --cases runtime/reproduced-cases.json.gz --report evidence/reproduced-reconciliation.json
```

The first verification uses the retained cases. The second qualifies freshly recomputed cases against original source counts. The oracle checks the exact case selection and method/source bindings, not just a convenient subset of successful rows.

`qualify_lifecycle.py` creates its own temporary fixture database and child process. It kills that owned process before commit and after commit but before acknowledgment, checks SQLite integrity, then retries twice. It never kills the preview or changes publisher data.

For a new source or incompatible projection version, use a **new database path**. Do not overwrite a database containing plans/legacy records. If startup detects projection corruption, retain the old file for investigation, build a separate cache, and compare it using the independent oracle. An old frozen export must be reproduced with its recorded implementation rather than bypassing the mismatch check.

## Optional source rehydration

`python scripts/fetch_archive.py` validates existing wrappers or downloads the official pinned OSF version-1 files. It hashes original bytes before accepting the gzip wrapper and never labels those originals corrected. The normal run and CI do not need this network step.

The hosted browser script is `scripts/verify_browser.py`, pinned to Playwright 1.58.0 on Ubuntu 24.04. It creates a separate owned server/database, records the actual UI workflow, downloads JSON, tests reload/freeze behavior and a labeled HTML-looking text fixture, and cleans up its process. Local screenshots are captured separately in a local browser; no local Playwright execution is claimed.

For the retained actual-browser evidence, `python scripts/verify_browser_exports.py evidence/browser-analysis.json evidence/browser-frozen-analysis.json` verifies the downloads against original source rows. `python scripts/verify_saved_browser_state.py` additionally checks exact saved history against the original demo database; a freshly rebuilt cache has no saved demo plan, so that historical-state check is only appropriate when the captured database is still available. The recorded result is retained for readers of a fresh checkout.
