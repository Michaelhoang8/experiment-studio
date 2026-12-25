"""Weight a survey so it looks like the country, then tabulate it with honest margins of error."""

import csv
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent

# United States adults. Sex and age: 2010 Census, table DP-1. Schooling: March 2013 Current Population
# Survey, NCES Digest table 104.30, in thousands. The survey groups 60 with 45-59, so a slice of the
# 60-64 band moves down with it.
SIXTY = 16_817_924 / 5
UNDER_30 = 234_564_071 - sum((19_962_099, 20_179_642, 20_890_964, 22_708_591, 22_298_125, 19_664_805, 16_817_924, 40_267_984))
COUNTRY = {
    "Gender": {"Female": 120_727_881, "Male": 113_836_190},
    "Age": {
        "18-29": UNDER_30,
        "30-44": 19_962_099 + 20_179_642 + 20_890_964,
        "45-60": 22_708_591 + 22_298_125 + 19_664_805 + SIXTY,
        "> 60": 16_817_924 - SIXTY + 40_267_984,
    },
    "Schooling": {
        "High school or less": 10_367 + 15_811 + 3_581 + 69_985,
        "Some college": 46_467 + 22_196,
        "Bachelor's degree": 44_378,
        "Graduate degree": 17_586 + 6_558,
    },
}
SCHOOL = {
    "Less than high school degree": "High school or less",
    "High school degree": "High school or less",
    "Some college or Associate degree": "Some college",
    "Bachelor degree": "Bachelor's degree",
    "Graduate degree": "Graduate degree",
}
ASKED = {
    "recline": ("Is itrude to recline your seat on a plane?", "Recline your seat"),
    "unruly": ("In general, is it rude to knowingly bring unruly children on a plane?", "Bring unruly children"),
    "walk": ("Is itrude to wake a passenger up if you are trying to walk around?", "Wake someone to stretch your legs"),
    "bathroom": ("Is it rude to wake a passenger up if you are trying to go to the bathroom?", "Wake someone to use the bathroom"),
    "baby": ("In general, is itrude to bring a baby on a plane?", "Bring a baby"),
    "friends": ("Is it rude to ask someone to switch seats with you in order to be closer to friends?", "Ask to swap seats to be near friends"),
    "family": ("Is itrude to ask someone to switch seats with you in order to be closer to family?", "Ask to swap seats to be near family"),
    "talk": ("Generally speaking, is it rude to say more than a few words tothe stranger sitting next to you on a plane?", "Chat with a stranger"),
    "move": ("Is itrude to move to an unsold seat on a plane?", "Move to an empty seat"),
}
HABIT = {"Always": "Always or usually", "Usually": "Always or usually", "About half the time": "Sometimes", "Once in a while": "Sometimes", "Never": "Never"}


def height(text):
    if not text:
        return ""
    if text.startswith("Under"):
        return "Under 5'6\""
    feet, inches = text.split('"')[0].split("'")
    tall = int(feet) * 12 + int(inches)
    return "Under 5'6\"" if tall < 66 else "5'6\" to 5'11\"" if tall < 72 else "6'0\" and up"


def read():
    with (HERE / "answers.csv").open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        r["Schooling"] = SCHOOL.get(r["Education"], "")
        r["Children at home"] = {"Yes": "Has children under 18", "No": "No children under 18"}.get(r["Do you have any children under 18?"], "")
        r["Reclines"] = HABIT.get(r["Do you ever recline your seat when you fly?"], "")
        r["Height"] = height(r["How tall are you?"])
    return rows


def rake(rows, country=COUNTRY, rounds=200):
    """Adjust one trait at a time, over and over, until every trait matches the country at once."""
    masks = [(np.array([r[trait] == level for r in rows]), count / sum(levels.values())) for trait, levels in country.items() for level, count in levels.items()]
    w = np.ones(len(rows))
    for _ in range(rounds):
        before = w.copy()
        for mask, share in masks:
            w[mask] *= share * w.sum() / w[mask].sum()
        if np.abs(w - before).max() < 1e-12:
            break
    return w / w.mean()


def share(y, w):
    """A weighted share and its standard error. Uneven weights widen the error, as they should."""
    p = float((w * y).sum() / w.sum())
    return p, float(np.sqrt((w**2 * (y - p) ** 2).sum()) / w.sum())


def effective(w):
    """How many equally weighted people would be as informative (Kish)."""
    return float(w.sum() ** 2 / (w**2).sum())


def holm(ps):
    """Correct for asking many questions at once, so lucky differences don't get called real."""
    order, out, worst = np.argsort(ps), np.empty(len(ps)), 0.0
    for rank, i in enumerate(order):
        worst = max(worst, min(1.0, (len(ps) - rank) * ps[i]))
        out[i] = worst
    return out
