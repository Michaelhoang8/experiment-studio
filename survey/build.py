"""Tabulate every question and pack the page into one file: python -m survey.build"""

import base64
import json
from pathlib import Path

import numpy as np
from scipy.stats import norm

from . import tabulate as t

HERE = Path(__file__).parent
GROUPS = {
    "Age": ["18-29", "30-44", "45-60", "> 60"],
    "Gender": ["Female", "Male"],
    "Schooling": list(t.COUNTRY["Schooling"]),
    "Children at home": ["Has children under 18", "No children under 18"],
    "Height": ["Under 5'6\"", "5'6\" to 5'11\"", "6'0\" and up"],
    "Reclines": ["Always or usually", "Sometimes", "Never"],
}


def results():
    everyone = t.read()
    known = [r for r in everyone if all(r[k] for k in t.COUNTRY)]
    weights = t.rake(known)
    mix = [
        [trait, level, round(sum(r[trait] == level for r in known) / len(known), 4), round(count / sum(levels.values()), 4)]
        for trait, levels in t.COUNTRY.items()
        for level, count in levels.items()
    ]
    questions, tests = [], []
    for key, (column, label) in t.ASKED.items():
        told = np.array([bool(r[column]) for r in known])
        rows, w = [r for r, ok in zip(known, told) if ok], weights[told]
        y = np.array([not r[column].startswith("No") for r in rows], float)
        raw, raw_error = t.share(y, np.ones(len(y)))
        even, even_error = t.share(y, w)
        q = {"key": key, "label": label, "people": len(y), "like": round(t.effective(w)), "raw": [round(raw, 4), round(raw_error, 4)], "even": [round(even, 4), round(even_error, 4)], "groups": []}
        for trait, levels in GROUPS.items():
            for level in levels:
                inside, outside = np.array([r[trait] == level for r in rows]), np.array([r[trait] not in ("", level) for r in rows])
                p, error = t.share(y[inside], w[inside])
                other, other_error = t.share(y[outside], w[outside])
                z = (p - other) / np.hypot(error, other_error)
                q["groups"].append([trait, level, int(inside.sum()), round(p, 4), round(error, 4)])
                # In a two-way split the second group is the first one again, so test it once.
                tests.append([2 * norm.sf(abs(z)) if len(levels) > 2 or level == levels[0] else None, p > other, q["groups"][-1]])
        questions.append(q)
    counted = [x for x in tests if x[0] is not None]
    tempting = int(sum(x[0] < 0.05 for x in counted))
    for x, p in zip(counted, t.holm([x[0] for x in counted])):
        x[0] = p
    for i, x in enumerate(tests):
        p = tests[i - 1][0] if x[0] is None else x[0]
        x[2].append((1 if x[1] else -1) if p < 0.05 else 0)
    return {
        "asked": len(everyone),
        "known": len(known),
        "mix": mix,
        "heaviest": round(float(weights.max()), 1),
        "tests": len(counted),
        "tempting": tempting,
        "real": int(sum(x[0] < 0.05 for x in counted)),
        "questions": questions,
    }


def page(text):
    font = base64.b64encode((HERE / "page/text.woff2").read_bytes()).decode()
    code = (HERE / "page/page.js").read_text(encoding="utf-8")
    return (HERE / "page/source.html").read_text(encoding="utf-8").replace("@@FONT@@", font).replace("@@CODE@@", code).replace("@@DATA@@", text)


def main():
    data = results()
    text = json.dumps(data, separators=(",", ":"))
    (HERE / "results.json").write_text(text + "\n", encoding="utf-8", newline="\n")
    (HERE / "index.html").write_text(page(text), encoding="utf-8", newline="\n")
    print(data["asked"], data["known"], data["heaviest"], data["tests"], data["tempting"], data["real"])
    for q in data["questions"]:
        print(q["label"], q["people"], q["like"], q["raw"], q["even"], [(g[1], g[2], g[3]) for g in q["groups"] if g[5]])


if __name__ == "__main__":
    main()
