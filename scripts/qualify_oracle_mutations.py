"""Ensure independent qualification rejects omitted or altered real-data evidence."""

import argparse
import gzip
import json
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", default="data/experiment-studio.db")
    args = parser.parse_args()
    original = gzip.decompress((ROOT / "tests/analysis-cases.json.gz").read_bytes())
    outcomes = []
    for mutation, expected in (
        (
            "missing_case",
            "Missing, duplicated, reordered or altered qualification cases",
        ),
        ("wrong_probability", "p_value differs"),
        ("changed_implementation", "Analysis implementation binding differs"),
    ):
        data = json.loads(original)
        if mutation == "missing_case":
            data["cases"].pop()
        elif mutation == "wrong_probability":
            next(case for case in data["cases"] if case["comparisons"])["comparisons"][
                0
            ]["raw_p"] = 0.123456789
        else:
            data["cases"][0]["method_binding"]["source_sha256"]["lab/statistics.py"] = (
                "0" * 64
            )
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "mutated.json.gz"
            path.write_bytes(gzip.compress(json.dumps(data).encode(), mtime=0))
            result = subprocess.run(
                [
                    sys.executable,
                    "scripts/verify_archive.py",
                    "--database",
                    args.database,
                    "--cases",
                    str(path),
                    "--report",
                    str(Path(folder) / "must-not-pass.json"),
                ],
                cwd=ROOT,
                capture_output=True,
                text=True,
                encoding="utf-8",
                timeout=120,
            )
            assert result.returncode != 0 and expected in result.stderr, (
                mutation,
                result.returncode,
                result.stderr[-1000:],
            )
            assert not (Path(folder) / "must-not-pass.json").exists()
            outcomes.append(
                {"mutation": mutation, "rejected": True, "reason": expected}
            )
    report = {
        "status": "passed",
        "at": datetime.now(timezone.utc).isoformat(),
        "scope": "Three actual subprocess runs of the independent all-source oracle against separately mutated evidence files. Publisher sources and the live database are read-only.",
        "cases": outcomes,
    }
    (ROOT / "runtime").mkdir(exist_ok=True)
    (ROOT / "runtime/oracle-mutations.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(report))


if __name__ == "__main__":
    main()
