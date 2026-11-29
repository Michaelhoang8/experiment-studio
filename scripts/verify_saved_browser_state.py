"""Reconcile a native frozen download with read-only SQLite; no app imports."""

import argparse
import hashlib
import json
import sqlite3
from pathlib import Path


def verify(download, database):
    document = json.loads(download.read_text(encoding="utf-8"))
    expected = document["specification"]
    with sqlite3.connect(
        f"file:{database.resolve().as_posix()}?mode=ro", uri=True
    ) as db:
        db.row_factory = sqlite3.Row
        row = db.execute(
            "SELECT * FROM analysis_plans WHERE id=?", (expected["id"],)
        ).fetchone()
        assert row is not None, "Downloaded specification is absent from SQLite"
        actual = dict(row)
        actual["payload"] = json.loads(actual["payload"])
        actual["history"] = []
        for event in db.execute(
            "SELECT * FROM analysis_events WHERE plan_id=? ORDER BY revision",
            (expected["id"],),
        ):
            value = dict(event)
            value["payload"] = json.loads(value["payload"])
            actual["history"].append(value)
        assert (
            actual == expected
        ), "Downloaded specification/history differs from SQLite"
    return {
        "status": "passed",
        "scope": "Exact native download versus read-only SQLite, including every historical payload and timestamp; no application imports.",
        "download_sha256": hashlib.sha256(download.read_bytes()).hexdigest(),
        "specification_id": expected["id"],
        "revision": expected["revision"],
        "state": expected["status"],
        "history_actions": [event["action"] for event in expected["history"]],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--download", type=Path, default=Path("evidence/browser-frozen-analysis.json")
    )
    parser.add_argument(
        "--database", type=Path, default=Path("data/experiment-studio.db")
    )
    parser.add_argument(
        "--output", type=Path, default=Path("evidence/browser-sqlite-verification.json")
    )
    args = parser.parse_args()
    report = verify(args.download, args.database)
    args.output.write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    print(json.dumps(report))
