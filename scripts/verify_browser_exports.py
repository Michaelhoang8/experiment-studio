"""Reconcile actual downloaded analyses directly to publisher rows; no app imports."""

import argparse
import csv
import gzip
import hashlib
import json
import math
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from scipy.stats import chi2_contingency, fisher_exact

from verify_archive import canon, sha, wilson, newcombe, EXPECTED_HASHES

ROOT = Path(__file__).resolve().parents[1]


def verify(path):
    raw_export = path.read_bytes()
    export = json.loads(raw_export)
    result = export.get("analysis", export)
    test_id = result["experiment"]["id"]
    partition = result["experiment"]["partition"]
    manifest = json.loads(
        (ROOT / "archive/source/sources.json").read_text(encoding="utf-8")
    )
    source = next(item for item in manifest["files"] if item["partition"] == partition)
    source_path = ROOT / source["file"]
    source_hash = hashlib.sha256()
    with gzip.open(source_path, "rb") as stream:
        while chunk := stream.read(1024 * 1024):
            source_hash.update(chunk)
    assert source_hash.hexdigest() == EXPECTED_HASHES[partition]
    projected = []
    with gzip.open(source_path, "rt", encoding="utf-8", newline="") as stream:
        for ordinal, row in enumerate(csv.DictReader(stream), 1):
            if row["clickability_test_id"] != test_id:
                continue
            projected.append(
                {
                    "uid": f"{partition}:{ordinal}",
                    "test_id": test_id,
                    "partition": partition,
                    "ordinal": ordinal,
                    "publisher_index": row[""],
                    "created_at": row["created_at"],
                    "headline": row["headline"],
                    "image_id": row["eyecatcher_id"],
                    "impressions": int(row["impressions"]),
                    "clicks": int(row["clicks"]),
                    "raw_json": canon(row),
                }
            )
    assert (
        projected
        and sha(projected)
        == result["input_sha256"]
        == result["experiment"]["input_sha256"]
    )
    assert len(projected) == len(result["arms"]) == result["experiment"]["arm_count"]
    assert (
        sum(arm["impressions"] for arm in projected)
        == result["experiment"]["impressions"]
    )
    assert sum(arm["clicks"] for arm in projected) == result["experiment"]["clicks"]
    dates = [arm["created_at"][:10] for arm in projected]
    blockers = []
    if any("2013-06-25" <= value <= "2014-01-10" for value in dates):
        blockers.append("publisher_notice_window")
    if len(projected) < 2:
        blockers.append("fewer_than_two_arms")
    if any(arm["impressions"] == 0 for arm in projected):
        blockers.append("zero_impressions")
    if any(not arm["headline"].strip() for arm in projected):
        blockers.append("missing_headline")
    if any(not arm["image_id"].strip() for arm in projected):
        blockers.append("missing_image_identifier")
    assert result["blockers"] == blockers
    assert result["eligible"] == (not blockers)
    assert result["experiment"]["created_date"] == min(dates)
    assert result["family_size"] == len(projected) - 1
    maximum_error = 0.0

    def close(actual, expected):
        nonlocal maximum_error
        error = float(np.max(np.abs(np.asarray(actual) - np.asarray(expected))))
        assert math.isfinite(error) and error <= 2e-12, error
        maximum_error = max(maximum_error, error)

    for actual, original in zip(result["arms"], projected):
        assert actual["uid"] == original["uid"]
        assert actual["source_fields"] == json.loads(original["raw_json"])
        for key in (
            "ordinal",
            "headline",
            "image_id",
            "impressions",
            "clicks",
            "created_at",
            "publisher_index",
        ):
            assert actual[key] == original[key]
        if original["impressions"]:
            close(actual["rate"], original["clicks"] / original["impressions"])
        else:
            assert actual["rate"] is None
        if result["eligible"]:
            close(
                actual["rate_interval"],
                wilson(original["clicks"], original["impressions"], result["alpha"]),
            )
        else:
            assert actual["rate_interval"] is None
    comparator = next(arm for arm in projected if arm["uid"] == result["baseline_uid"])
    if result["eligible"]:
        assert [c["uid"] for c in result["comparisons"]] == [
            a["uid"] for a in projected if a["uid"] != comparator["uid"]
        ]
        pvalues = []
        for comparison in result["comparisons"]:
            assert comparison["comparator_uid"] == comparator["uid"]
            arm = next(a for a in projected if a["uid"] == comparison["uid"])
            a, an, b, bn = (
                comparator["clicks"],
                comparator["impressions"],
                arm["clicks"],
                arm["impressions"],
            )
            pool = (a + b) / (an + bn)
            sparse = min(an * pool, bn * pool, an * (1 - pool), bn * (1 - pool)) < 5
            table = [[a, an - a], [b, bn - b]]
            pvalue = float(
                fisher_exact(table).pvalue
                if sparse
                else chi2_contingency(table, correction=False).pvalue
            )
            pvalues.append(pvalue)
            close(comparison["raw_p"], pvalue)
            close(comparison["difference"], b / bn - a / an)
            close(comparison["interval"], newcombe(a, an, b, bn, result["alpha"]))
            close(
                comparison["family_interval"],
                newcombe(a, an, b, bn, result["alpha"] / (len(projected) - 1)),
            )
        order = np.argsort(pvalues, kind="stable")
        adjusted = np.minimum(
            1,
            np.maximum.accumulate(
                np.asarray(pvalues)[order] * np.arange(len(order), 0, -1)
            ),
        )
        back = np.empty(len(order))
        back[order] = adjusted
        close([c["holm_p"] for c in result["comparisons"]], back)
        assert [c["nominal_reject"] for c in result["comparisons"]] == list(
            back <= result["alpha"]
        )
    else:
        assert result["comparisons"] == []
    for name, expected in result["method_binding"]["source_sha256"].items():
        assert name in ("lab/statistics.py", "lab/archive.py")
        assert (
            hashlib.sha256(
                (ROOT / name).read_bytes().replace(b"\r\n", b"\n")
            ).hexdigest()
            == expected
        )
    assert set(result["method_binding"]["source_sha256"]) == {
        "lab/statistics.py",
        "lab/archive.py",
    }
    if "specification" in export:
        plan = export["specification"]
        assert plan["status"] == "frozen"
        assert plan["payload"]["input_sha256"] == result["input_sha256"]
        assert plan["payload"]["method_binding"] == result["method_binding"]
        assert plan["payload"]["family"] == [c["uid"] for c in result["comparisons"]]
        assert plan["payload"]["baseline_uid"] == result["baseline_uid"]
        assert plan["payload"]["alpha"] == result["alpha"]
        assert sha(result) == export["analysis_sha256"]
        history = plan["history"]
        assert [event["revision"] for event in history] == list(
            range(1, plan["revision"] + 1)
        )
        assert history[0]["action"] == "created" and history[-1]["action"] == "freeze"
        assert history[-1]["payload"] == plan["payload"]
        assert all(event["plan_id"] == plan["id"] for event in history)
    return {
        "file": path.relative_to(ROOT).as_posix(),
        "bytes": len(raw_export),
        "sha256": hashlib.sha256(raw_export).hexdigest(),
        "source_test_id": test_id,
        "publisher_csv_sha256": source_hash.hexdigest(),
        "source_rows": [a["ordinal"] for a in projected],
        "input_sha256": result["input_sha256"],
        "alpha": result["alpha"],
        "comparator_uid": result["baseline_uid"],
        "maximum_absolute_numeric_error": maximum_error,
        "frozen_history_checked": "specification" in export,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="+", type=Path)
    args = parser.parse_args()
    report = {
        "status": "passed",
        "at": datetime.now(timezone.utc).isoformat(),
        "scope": "Actual supplied download bytes reconciled directly to publisher CSV rows and separate statistical paths; no app imports. Fisher shares SciPy.",
        "files": [verify(path.resolve()) for path in args.files],
    }
    (ROOT / "evidence/browser-export-verification.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(report))
