"""Explicit, bounded fixed-horizon methods for aggregate binomial arms.

These are nominal retrospective calculations, not a claim that the archive
records independent people, fixed stopping, or a prospective analysis plan.
"""

import math
from statistics import NormalDist

from scipy.stats import chisquare, fisher_exact


def validate_counts(successes, total):
    if type(total) is not int or not 1 <= total <= 100_000_000:
        raise ValueError("Impressions must be an integer from 1 to 100,000,000")
    if type(successes) is not int or not 0 <= successes <= total:
        raise ValueError("Clicks must be an integer between zero and impressions")


def wilson(successes, total, alpha=0.05):
    validate_counts(successes, total)
    if alpha not in (0.01, 0.05, 0.1) and not 0.0001 <= alpha <= 0.1:
        raise ValueError("Invalid interval error rate")
    z = NormalDist().inv_cdf(1 - alpha / 2)
    p = successes / total
    denominator = 1 + z * z / total
    center = (p + z * z / (2 * total)) / denominator
    radius = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total**2)) / denominator
    return [max(0.0, center - radius), min(1.0, center + radius)]


def difference_interval(a_clicks, a_n, b_clicks, b_n, alpha):
    """Newcombe independent Wilson difference, B minus A, without continuity correction."""
    al, au = wilson(a_clicks, a_n, alpha)
    bl, bu = wilson(b_clicks, b_n, alpha)
    a, b = a_clicks / a_n, b_clicks / b_n
    return [
        max(-1.0, b - a - math.hypot(b - bl, au - a)),
        min(1.0, b - a + math.hypot(bu - b, a - al)),
    ]


def comparison_p(a_clicks, a_n, b_clicks, b_n):
    validate_counts(a_clicks, a_n)
    validate_counts(b_clicks, b_n)
    pooled = (a_clicks + b_clicks) / (a_n + b_n)
    expected = (a_n * pooled, b_n * pooled, a_n * (1 - pooled), b_n * (1 - pooled))
    if min(expected) < 5:
        value = fisher_exact(
            [[a_clicks, a_n - a_clicks], [b_clicks, b_n - b_clicks]]
        ).pvalue
        return float(value), "Fisher exact, two-sided"
    se = math.sqrt(pooled * (1 - pooled) * (1 / a_n + 1 / b_n))
    z = (b_clicks / b_n - a_clicks / a_n) / se
    return math.erfc(abs(z) / math.sqrt(2)), "Pooled two-proportion z, two-sided"


def holm(values):
    """Step-down adjusted p-values, mapped back to the declared family order."""
    if not values or any(not math.isfinite(p) or not 0 <= p <= 1 for p in values):
        raise ValueError("Expected a non-empty finite p-value family")
    result = [0.0] * len(values)
    running = 0.0
    for rank, index in enumerate(
        sorted(range(len(values)), key=lambda i: (values[i], i))
    ):
        running = max(running, min(1.0, (len(values) - rank) * values[index]))
        result[index] = running
    return result


def allocation_diagnostic(counts):
    if len(counts) < 2 or any(type(n) is not int or n < 0 for n in counts):
        return {
            "status": "unavailable",
            "reason": "At least two nonnegative arm counts are required",
        }
    expected = sum(counts) / len(counts)
    if expected < 5 or min(counts) < 5:
        return {
            "status": "unavailable",
            "reason": "Chi-square count approximation is too sparse",
        }
    result = chisquare(counts)
    return {
        "status": "calculated",
        "statistic": float(result.statistic),
        "p_value": float(result.pvalue),
        "degrees_of_freedom": len(counts) - 1,
        "assumption": "Equal allocation to every package and independent allocation units",
        "threshold": 0.001,
        "flagged": bool(result.pvalue < 0.001),
        "interpretation": "Diagnostic only; unequal allocations do not prove a randomization fault",
    }


def analyze(arms, baseline_uid, alpha=0.05, blockers=()):
    if type(alpha) not in (int, float) or alpha not in (0.01, 0.05, 0.1):
        raise ValueError("Alpha must be 0.01, 0.05 or 0.1")
    if not 1 <= len(arms) <= 20 or len({a["uid"] for a in arms}) != len(arms):
        raise ValueError("Expected 1–20 distinct arms")
    baseline = next((a for a in arms if a["uid"] == baseline_uid), None)
    if baseline is None:
        raise ValueError("The comparator must belong to this experiment")
    output = []
    valid = all(
        type(a["impressions"]) is int
        and 0 < a["impressions"] <= 100_000_000
        and type(a["clicks"]) is int
        and 0 <= a["clicks"] <= a["impressions"]
        for a in arms
    )
    permitted = valid and len(arms) >= 2 and not blockers
    for arm in arms:
        row = dict(arm)
        row["rate"] = (
            arm["clicks"] / arm["impressions"] if arm["impressions"] > 0 else None
        )
        row["rate_interval"] = (
            wilson(arm["clicks"], arm["impressions"], alpha) if permitted else None
        )
        output.append(row)
    comparisons = []
    if permitted:
        family_size = len(arms) - 1
        for arm in arms:
            if arm["uid"] == baseline_uid:
                continue
            a, an, b, bn = (
                baseline["clicks"],
                baseline["impressions"],
                arm["clicks"],
                arm["impressions"],
            )
            p, method = comparison_p(a, an, b, bn)
            comparisons.append(
                {
                    "uid": arm["uid"],
                    "comparator_uid": baseline_uid,
                    "difference": b / bn - a / an,
                    "interval": difference_interval(a, an, b, bn, alpha),
                    "family_interval": difference_interval(
                        a, an, b, bn, alpha / family_size
                    ),
                    "raw_p": p,
                    "p_method": method,
                }
            )
        for row, adjusted in zip(comparisons, holm([r["raw_p"] for r in comparisons])):
            row["holm_p"] = adjusted
            row["nominal_reject"] = adjusted <= alpha
    return {
        "arms": output,
        "comparisons": comparisons,
        "baseline_uid": baseline_uid,
        "alpha": alpha,
        "family_size": max(0, len(arms) - 1),
        "eligible": permitted,
        "blockers": list(blockers),
        "allocation": allocation_diagnostic([a["impressions"] for a in arms]),
        "methods": {
            "rates": "Pointwise Wilson intervals",
            "differences": "Newcombe independent-Wilson intervals, package minus comparator",
            "family_intervals": "Bonferroni-adjusted Newcombe intervals; approximate nominal family coverage",
            "p_values": "Holm adjustment across all other packages versus the declared comparator",
            "scope": "One experiment only; no adjustment across archive searches or changed comparators",
        },
        "caveat": "Retrospective nominal inference. Stopping rules and independent participant assignments are not available. A frozen retrospective specification is not preregistration.",
    }
