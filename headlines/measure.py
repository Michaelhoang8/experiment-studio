"""What makes a headline get clicked, and can you trust the winner? From 32,487 real tests by the news site Upworthy.

    python -m headlines.measure          writes headlines/results.json and headlines/pairs.json

Only headlines shown with the same picture, in the same test, are ever compared, so the picture can't be the reason.
Tests from the months when readers may not have been shared out fairly are left out, as the archive's keepers advise.
"""

from __future__ import annotations

import collections
import csv
import gzip
import json
import re
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
SOURCE = HERE.parent / "archive" / "source"
UNFAIR = ("2013-06-25", "2014-01-10")
ENOUGH = 1000  # times a headline had to be shown

HABITS = {
    "exclaim": ("Has an exclamation mark", r"!"),
    "question": ("Asks a question", r"\?"),
    "how": ("Starts with why, how or what", r"^(why|how|what)\b"),
    "short": ("Is the short one", None),
    "cheer": ("Has a cheery word, like amazing or love", r"\b(best|love|amazing|awesome|beautiful|great|wonderful|brilliant|perfect|happy|incredible|hilarious)\b"),
    "you": ("Says you or your", r"\byou(r|'re|’re)?\b"),
    "gloom": ("Has a gloomy word, like worst or never", r"\b(worst|never|hate|wrong|awful|terrible|bad|sad|angry|scary|horrible|nothing|dead|death)\b"),
    "number": ("Has a number in it", r"\d"),
    "this": ("Says this or these", r"\b(this|these)\b"),
    "person": ("Is about a he or a she", r"\b(he|she|his|her|him)\b"),
}


def has(habit: str, headline: str) -> bool:
    return bool(re.search(HABITS[habit][1], headline, re.I))


def sets() -> list[tuple[str, dict[str, list[int]]]]:
    """Every group of headlines that ran against each other with one picture: {headline: [shown, clicked]}."""
    csv.field_size_limit(10**9)
    tests = collections.defaultdict(list)
    for name in ("confirmatory", "exploratory", "holdout"):
        with gzip.open(SOURCE / f"{name}.csv.gz", "rt", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                tests[r["clickability_test_id"]].append((r["created_at"][:10], r["headline"].strip(), r["eyecatcher_id"], int(float(r["impressions"])), int(float(r["clicks"]))))
    out = []
    for key, rows in tests.items():
        if any(UNFAIR[0] <= day <= UNFAIR[1] or not picture for day, _, picture, _, _ in rows):
            continue
        by = collections.defaultdict(dict)
        for _, headline, picture, shown, clicked in rows:
            tally = by[picture].setdefault(headline, [0, 0])
            tally[0] += shown
            tally[1] += clicked
        for group in by.values():
            group = {h: c for h, c in group.items() if h and c[0] >= ENOUGH}
            if len(group) > 1:
                out.append((key, group))
    return out


def rate(tallies) -> float:
    return np.log((sum(c for _, c in tallies) + 0.5) / sum(s for s, _ in tallies))


def habit(groups, name: str, rng) -> dict:
    """How much more, or less, the headlines with this habit were clicked than the ones beside them without it."""
    gaps = collections.defaultdict(list)
    for key, group in groups:
        if name == "short":
            by = sorted(group, key=len)
            if len(by[0]) > 0.75 * len(by[-1]):
                continue
            a, b = [group[by[0]]], [group[by[-1]]]
        else:
            a, b = [c for h, c in group.items() if has(name, h)], [c for h, c in group.items() if not has(name, h)]
        if a and b:
            gaps[key].append(rate(a) - rate(b))
    d = np.array([np.mean(g) for g in gaps.values()])
    again = [d[rng.integers(0, len(d), len(d))].mean() for _ in range(1000)]
    pc = lambda x: round(float(np.exp(x) - 1) * 100, 1)  # noqa: E731
    return {"name": HABITS[name][0], "tests": len(d), "lift": pc(d.mean()), "low": pc(np.quantile(again, 0.025)), "high": pc(np.quantile(again, 0.975)), "won": round(float(np.mean([np.mean([x > 0 for x in g]) for g in gaps.values()])) * 100, 1)}


def curse(groups, rng, times: int = 10) -> dict:
    """Pick the winner on a random half of the readers, then see how it does with the other half."""
    promised, delivered, again, n = [], [], 0, 0
    for _, group in groups:
        c = np.array(list(group.values()))
        if c[:, 1].sum() < 20:
            continue
        for _ in range(times):
            shown = c[:, 0] // 2
            first = rng.hypergeometric(c[:, 1], c[:, 0] - c[:, 1], shown)
            one, two = first / shown, (c[:, 1] - first) / (c[:, 0] - shown)
            if not one.any() or not two.any():
                continue
            w = one.argmax()
            promised.append(one[w] / one.mean() - 1)
            delivered.append(two[w] / two.mean() - 1)
            again += two.argmax() == w
            n += 1
    return {"sets": n // times, "promised": round(float(np.median(promised)) * 100), "delivered": round(float(np.median(delivered)) * 100), "again": round(again / n * 100)}


KEEP_OUT = re.compile(r"\b(rap|suicid|abus|abort|porn|sex|gun|shoot|shot|kill|murder|terror|nazi|slave|cancer|dead|death|die|dying|gay|lesbian|trans|muslim|christ|jew|black|white|race|racis|obama|romney|bush|republican|democrat|gop|congress|senat|president|politic|fat|obes|drug|drunk|naked|nude|breast|vagina|penis|condom|hell|damn|crap|ass|shit|f\*|pussy|bitch|war|bomb|syria|israel|police|cop|jail|prison|beat|assault|victim|homeless|hiv|aids|autis|disab|depress|bully|bullied|boob|nipple|perv|religio|islam|bigot|holocaust|auschwitz|ebola|sh\*|bride|property of|disease|alzheimer|losing her|lose their|ugly|cheated|slut|spank|911|mooning|devastat|badass|genius\. \|<|condescend)", re.I)


def pairs(groups, want: int = 60) -> list[dict]:
    """Two headlines, one picture, and a gap too big to be luck. Heavy subjects are left out of the game."""
    out = []
    for key, group in groups:
        rows = sorted(((c[1] / c[0], h, c) for h, c in group.items() if c[0] >= 2500), reverse=True)
        if len(rows) < 2:
            continue
        (p, a, ca), (q, b, cb) = rows[0], rows[-1]
        both = (ca[1] + cb[1]) / (ca[0] + cb[0])
        z = (p - q) / np.sqrt(both * (1 - both) * (1 / ca[0] + 1 / cb[0]))
        words = set(re.findall(r"\w+", a.lower())), set(re.findall(r"\w+", b.lower()))
        if z > 4 and cb[1] >= 15 and 35 <= len(a) <= 120 and 35 <= len(b) <= 120 and not KEEP_OUT.search(a + " " + b) and len(words[0] & words[1]) / len(words[0] | words[1]) < 0.5:
            if any(len(words[0] & set(re.findall(r"\w+", x["won"][0].lower()))) / len(words[0]) > 0.6 for x in out):
                continue
            out.append({"test": key, "won": [a, *ca], "lost": [b, *cb]})
    out.sort(key=lambda x: x["test"][::-1])  # an order that has nothing to do with the headlines
    return out[:want]


def main() -> None:
    groups = sets()
    rng = np.random.default_rng(2015)
    habits = {k: habit(groups, k, rng) for k in HABITS}
    result = {"tests": len({k for k, _ in groups}), "headlines": sum(len(g) for _, g in groups), "shown": int(sum(c[0] for _, g in groups for c in g.values())), "habits": habits, "curse": curse(groups, rng)}
    (HERE / "results.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    (HERE / "pairs.json").write_text(json.dumps(pairs(groups), indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    for k, h in habits.items():
        print(k, h)
    print({k: v for k, v in result.items() if k != "habits"})


if __name__ == "__main__":
    main()
