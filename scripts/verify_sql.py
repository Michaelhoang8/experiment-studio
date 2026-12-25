"""Execute retained SQL against the actual local archive; no app imports."""

import argparse
import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", default="data/experiment-studio.db")
    args = parser.parse_args()
    db = sqlite3.connect(
        f"file:{Path(args.database).resolve().as_posix()}?mode=ro", uri=True
    )
    db.row_factory = sqlite3.Row
    try:
        db.execute("BEGIN")
        queries = {}
        for path in sorted((ROOT / "queries").glob("*.sql")):
            text = path.read_text(encoding="utf-8")
            rows = [dict(row) for row in db.execute(text)]
            queries[path.name] = {
                "sha256_lf": hashlib.sha256(
                    text.replace("\r\n", "\n").encode()
                ).hexdigest(),
                "rows": rows,
            }
        assert queries["conservation.sql"]["rows"] == []
        assert (
            sum(row["experiments"] for row in queries["package_components.sql"]["rows"])
            == 32487
        )
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
        ordinal_gaps = [
            dict(row)
            for row in db.execute(
                "SELECT partition FROM archive_arms GROUP BY partition HAVING MIN(ordinal)<>1 OR MAX(ordinal)<>COUNT(*) OR COUNT(DISTINCT ordinal)<>COUNT(*)"
            )
        ]
        assert ordinal_gaps == []
        search = "SELECT id FROM archive_tests WHERE blockers='[]' AND id IN (SELECT test_id FROM archive_arms WHERE headline LIKE ?) ORDER BY created_date DESC,id LIMIT 40"
        plan = [
            dict(row)
            for row in db.execute("EXPLAIN QUERY PLAN " + search, ("%climate%",))
        ]
        report = {
            "status": "passed",
            "at": datetime.now(timezone.utc).isoformat(),
            "sqlite_version": sqlite3.sqlite_version,
            "queries": queries,
            "foreign_key_errors": [],
            "ordinal_gaps": ordinal_gaps,
            "actual_search_plan": plan,
            "scope": "Retained real SQL queries on all source projections; EXPLAIN records access strategy, not a speedup or scale claim.",
        }
        (ROOT / "runtime").mkdir(exist_ok=True)
        (ROOT / "runtime/sql-reconciliation.json").write_text(
            json.dumps(report, indent=2) + "\n", encoding="utf-8"
        )
        print(json.dumps(report))
    finally:
        db.close()


if __name__ == "__main__":
    main()
