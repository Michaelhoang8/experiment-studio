"""Freeze deterministic real-source cases for a separate numerical oracle."""

import argparse
import gzip
import hashlib
import json
import sys
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from portfolio.db import connect
from lab.archive import test_detail


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", default="data/experiment-studio.db")
    parser.add_argument("--output", default="evidence/analysis-cases.json.gz")
    args = parser.parse_args()
    with closing(connect(args.database)) as db:
        all_ids = [r[0] for r in db.execute("SELECT id FROM archive_tests")]
        selected = sorted(
            all_ids, key=lambda value: hashlib.sha256(value.encode()).hexdigest()
        )[:384]
        # Add every exceptional metadata group and the largest declared family.
        selected += [
            r[0]
            for r in db.execute("SELECT MIN(id) FROM archive_tests GROUP BY blockers")
        ]
        selected += [
            db.execute(
                "SELECT id FROM archive_tests ORDER BY arm_count DESC,id LIMIT 1"
            ).fetchone()[0]
        ]
        cases = []
        for index, test_id in enumerate(sorted(set(selected))):
            alpha = (0.01, 0.05, 0.1)[index % 3]
            result = test_detail(db, test_id, alpha=alpha)
            cases.append(result)
            if index < 24 and result["eligible"]:
                cases.append(test_detail(db, test_id, result["arms"][-1]["uid"], alpha))
    data = {
        "selection": "First 384 SHA256-sorted publisher test IDs, one per blocker group and largest family; last-arm comparator for first 24 eligible selected positions",
        "cases": cases,
    }
    raw = (
        json.dumps(
            data,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        )
        + "\n"
    ).encode("utf-8")
    target = Path(args.output)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(gzip.compress(raw, mtime=0))
    print(
        json.dumps(
            {
                "cases": len(cases),
                "comparisons": sum(len(c["comparisons"]) for c in cases),
                "sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
            }
        )
    )


if __name__ == "__main__":
    main()
