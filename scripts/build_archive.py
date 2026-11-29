"""Reconstruct the local SQLite archive from pinned, committed source wrappers."""

import argparse
import json
import sys
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from portfolio.db import initialize, connect
from lab.archive import import_archive, summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", default="data/experiment-studio.db")
    parser.add_argument("--report", default="evidence/archive-import.json")
    args = parser.parse_args()
    initialize(args.database)
    import_archive(args.database)
    with closing(connect(args.database)) as db:
        report = summary(db)
    Path(args.report).parent.mkdir(parents=True, exist_ok=True)
    Path(args.report).write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(json.dumps(report["totals"]))


if __name__ == "__main__":
    main()
