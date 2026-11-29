"""Independent publisher/SQLite/numerical reconciliation; imports no app code.

Rebuilds every row projection from the exact publisher CSVs, then checks frozen
analysis cases using SciPy's separate Wilson implementation and chi-square
contingency test. Fisher calls share the established library, explicitly.
"""

import argparse
import csv
import gzip
import hashlib
import json
import math
import sqlite3
from collections import defaultdict, Counter
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from scipy.stats import binomtest, chi2_contingency, fisher_exact, chi2

ROOT = Path(__file__).resolve().parents[1]
EXPECTED_HASHES = {
    "exploratory": "8368313b060f4015a0c6fb34e6d788163cee29554144aba9390b14922eb9d8ce",
    "holdout": "93832660b831aca16bbe314c60dba4a6815b0a5f9cdded1217671cfbfa5186ea",
    "confirmatory": "b2a88288c88f2b67d40413c9bdbebe79a1c0b5d9a9354180549f59f3bfff685f",
}


def canon(value):
    return json.dumps(
        value,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
        allow_nan=False,
    )


def sha(value):
    return hashlib.sha256(canon(value).encode("utf-8")).hexdigest()


def wilson(c, n, alpha):
    result = binomtest(c, n).proportion_ci(confidence_level=1 - alpha, method="wilson")
    return np.array([result.low, result.high])


def newcombe(a, an, b, bn, alpha):
    ar, br = a / an, b / bn
    ai, bi = wilson(a, an, alpha), wilson(b, bn, alpha)
    return [
        br - ar - np.linalg.norm([br - bi[0], ai[1] - ar]),
        br - ar + np.linalg.norm([bi[1] - br, ar - ai[0]]),
    ]


def verify(database, cases_path):
    sources = json.loads(
        (ROOT / "archive/source/sources.json").read_text(encoding="utf-8")
    )
    assert [item["partition"] for item in sources["files"]] == list(
        EXPECTED_HASHES
    ), "Source inventory changed"
    db = sqlite3.connect(
        f"file:{Path(database).resolve().as_posix()}?mode=ro", uri=True
    )
    db.row_factory = sqlite3.Row
    grouped = defaultdict(list)
    source_reports = []
    try:
        for source in sources["files"]:
            path = ROOT / source["file"]
            digest = hashlib.sha256()
            size = 0
            with gzip.open(path, "rb") as stream:
                while block := stream.read(1024 * 1024):
                    digest.update(block)
                    size += len(block)
            assert (
                digest.hexdigest() == source["original_sha256"]
                and size == source["original_bytes"]
            ), "Original source hash differs"
            partition = source["partition"]
            assert (
                digest.hexdigest() == EXPECTED_HASHES[partition]
            ), "Pinned publisher content changed"
            cursor = iter(
                db.execute(
                    "SELECT * FROM archive_arms WHERE partition=? ORDER BY ordinal",
                    (partition,),
                )
            )
            impressions = clicks = count = 0
            with gzip.open(path, "rt", encoding="utf-8", newline="") as stream:
                for ordinal, raw in enumerate(csv.DictReader(stream), 1):
                    expected = {
                        "uid": f"{partition}:{ordinal}",
                        "test_id": raw["clickability_test_id"],
                        "partition": partition,
                        "ordinal": ordinal,
                        "publisher_index": raw[""],
                        "created_at": raw["created_at"],
                        "headline": raw["headline"],
                        "image_id": raw["eyecatcher_id"],
                        "impressions": int(raw["impressions"]),
                        "clicks": int(raw["clicks"]),
                        "raw_json": canon(raw),
                    }
                    assert (
                        dict(next(cursor)) == expected
                    ), f"Row projection mismatch {partition}:{ordinal}"
                    grouped[expected["test_id"]].append(expected)
                    impressions += expected["impressions"]
                    clicks += expected["clicks"]
                    count += 1
            assert next(cursor, None) is None, "Extra SQLite rows"
            source_reports.append(
                {
                    "partition": partition,
                    "rows": count,
                    "impressions": impressions,
                    "clicks": clicks,
                    "raw_sha256": digest.hexdigest(),
                }
            )
        assert db.execute("SELECT COUNT(*) FROM archive_arms").fetchone()[0] == sum(
            r["rows"] for r in source_reports
        )
        expected_tests = {}
        multi_date = 0
        straddling = []
        for key, arms in grouped.items():
            dates = [a["created_at"][:10] for a in arms]
            in_window = ["2013-06-25" <= value <= "2014-01-10" for value in dates]
            blockers = []
            if any(in_window):
                blockers.append("publisher_notice_window")
            if len(arms) < 2:
                blockers.append("fewer_than_two_arms")
            if any(a["impressions"] == 0 for a in arms):
                blockers.append("zero_impressions")
            if any(not a["headline"].strip() for a in arms):
                blockers.append("missing_headline")
            if any(not a["image_id"].strip() for a in arms):
                blockers.append("missing_image_identifier")
            assert len({a["partition"] for a in arms}) == 1
            multi_date += len(set(dates)) > 1
            if any(in_window) and not all(in_window):
                straddling.append(key)
            expected_tests[key] = {
                "id": key,
                "partition": arms[0]["partition"],
                "created_date": min(dates),
                "arm_count": len(arms),
                "impressions": sum(a["impressions"] for a in arms),
                "clicks": sum(a["clicks"] for a in arms),
                "risk": int(any(in_window)),
                "blockers": canon(blockers),
                "headline": arms[0]["headline"],
                "input_sha256": sha(arms),
            }
        actual_tests = {
            r["id"]: dict(r) for r in db.execute("SELECT * FROM archive_tests")
        }
        assert actual_tests == expected_tests, "Experiment projections differ"
        cases = json.loads(gzip.decompress(Path(cases_path).read_bytes()))["cases"]
        selected = sorted(
            grouped, key=lambda key: hashlib.sha256(key.encode()).hexdigest()
        )[:384]
        blocker_groups = defaultdict(list)
        for key, record in expected_tests.items():
            blocker_groups[record["blockers"]].append(key)
        selected.extend(min(values) for values in blocker_groups.values())
        selected.append(
            min(
                expected_tests, key=lambda key: (-expected_tests[key]["arm_count"], key)
            )
        )
        expected_case_keys = []
        for index, key in enumerate(sorted(set(selected))):
            alpha = (0.01, 0.05, 0.1)[index % 3]
            expected_case_keys.append((key, grouped[key][0]["uid"], alpha))
            if index < 24 and expected_tests[key]["blockers"] == "[]":
                expected_case_keys.append((key, grouped[key][-1]["uid"], alpha))
        assert [
            (case["experiment"]["id"], case["baseline_uid"], case["alpha"])
            for case in cases
        ] == expected_case_keys, (
            "Missing, duplicated, reordered or altered qualification cases"
        )
        expected_method_sources = {
            name: hashlib.sha256(
                (ROOT / name).read_bytes().replace(b"\r\n", b"\n")
            ).hexdigest()
            for name in ("lab/statistics.py", "lab/archive.py")
        }
        errors = Counter()
        worst = defaultdict(float)
        checks = 0

        def close(label, actual, expected, tolerance=2e-12):
            nonlocal checks
            error = float(np.max(np.abs(np.asarray(actual) - np.asarray(expected))))
            worst[label] = max(worst[label], error)
            checks += 1
            assert (
                math.isfinite(error) and error <= tolerance
            ), f"{label} differs by {error}"

        for case in cases:
            assert (
                case["method_binding"]["source_sha256"] == expected_method_sources
            ), "Analysis implementation binding differs"
            assert case["method_binding"]["version"] == "aggregate-inference-v1"
            key = case["experiment"]["id"]
            assert case["experiment"] == expected_tests[key]
            assert case["input_sha256"] == sha(grouped[key])
            eligible = expected_tests[key]["blockers"] == "[]"
            assert case["eligible"] == eligible
            assert [a["uid"] for a in case["arms"]] == [a["uid"] for a in grouped[key]]
            baseline = next(a for a in grouped[key] if a["uid"] == case["baseline_uid"])
            for stored, raw in zip(case["arms"], grouped[key]):
                assert stored["source_fields"] == json.loads(raw["raw_json"])
                assert (
                    stored["clicks"] == raw["clicks"]
                    and stored["impressions"] == raw["impressions"]
                )
                close("rates", stored["rate"], raw["clicks"] / raw["impressions"])
                if eligible:
                    close(
                        "wilson",
                        stored["rate_interval"],
                        wilson(raw["clicks"], raw["impressions"], case["alpha"]),
                    )
                else:
                    assert stored["rate_interval"] is None
            assert case["family_size"] == len(grouped[key]) - 1
            if not eligible:
                assert case["comparisons"] == []
                continue
            assert [r["uid"] for r in case["comparisons"]] == [
                a["uid"] for a in grouped[key] if a["uid"] != baseline["uid"]
            ]
            pvalues = []
            for comparison in case["comparisons"]:
                arm = next(a for a in grouped[key] if a["uid"] == comparison["uid"])
                a, an, b, bn = (
                    baseline["clicks"],
                    baseline["impressions"],
                    arm["clicks"],
                    arm["impressions"],
                )
                pooled = (a + b) / (an + bn)
                expected = [
                    an * pooled,
                    bn * pooled,
                    an * (1 - pooled),
                    bn * (1 - pooled),
                ]
                table = [[a, an - a], [b, bn - b]]
                p = (
                    fisher_exact(table).pvalue
                    if min(expected) < 5
                    else chi2_contingency(table, correction=False).pvalue
                )
                pvalues.append(float(p))
                errors["fisher" if min(expected) < 5 else "pooled_z"] += 1
                close("p_value", comparison["raw_p"], p)
                close("difference", comparison["difference"], b / bn - a / an)
                close(
                    "newcombe",
                    comparison["interval"],
                    newcombe(a, an, b, bn, case["alpha"]),
                )
                close(
                    "family_interval",
                    comparison["family_interval"],
                    newcombe(a, an, b, bn, case["alpha"] / (len(grouped[key]) - 1)),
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
            close("holm", [r["holm_p"] for r in case["comparisons"]], back)
            assert [r["nominal_reject"] for r in case["comparisons"]] == list(
                back <= case["alpha"]
            )
            counts = np.array([a["impressions"] for a in grouped[key]])
            statistic = float(np.sum((counts - counts.mean()) ** 2 / counts.mean()))
            close(
                "allocation_statistic", case["allocation"]["statistic"], statistic, 1e-9
            )
            close(
                "allocation_p",
                case["allocation"]["p_value"],
                chi2.sf(statistic, len(counts) - 1),
            )
        return {
            "status": "passed",
            "at": datetime.now(timezone.utc).isoformat(),
            "source_rows": sum(r["rows"] for r in source_reports),
            "experiments": len(grouped),
            "sources": source_reports,
            "multi_date_experiments": multi_date,
            "notice_boundary_straddling_ids": sorted(straddling),
            "cases": len(cases),
            "numerical_checks": checks,
            "comparison_methods": dict(errors),
            "maximum_absolute_errors": dict(worst),
            "cases_sha256": hashlib.sha256(Path(cases_path).read_bytes()).hexdigest(),
            "scope": "All source/SQLite fields and experiment projections; fixed real-data analysis cases. No app imports. Independent Wilson and chi-square implementation paths; Fisher shares SciPy. Not a proof of original randomization or stopping behavior.",
        }
    finally:
        db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", default="data/experiment-studio.db")
    parser.add_argument("--cases", default="evidence/analysis-cases.json.gz")
    parser.add_argument("--report", default="evidence/independent-reconciliation.json")
    args = parser.parse_args()
    result = verify(args.database, args.cases)
    Path(args.report).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result))
