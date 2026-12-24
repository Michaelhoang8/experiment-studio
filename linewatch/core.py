"""Control charts, where variation comes from, and how long each chart takes to notice a change."""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
from scipy.stats import norm

DATA = Path(__file__).parent / "source"
D2 = 1.128  # average gap between two neighbouring readings, in standard deviations
A2 = 0.577  # turns the average range of five readings into three-sigma limits for their mean


def line_widths() -> np.ndarray:
    """(cassette, wafer, site): 30 cassettes, 3 wafers from each, 5 places on every wafer."""
    rows = [line.split() for line in (DATA / "LITHOGRA.DAT").read_text().splitlines()[25:] if line.strip()]
    table = np.array(rows, float)
    index = table[:, :3].astype(int) - 1
    out = np.full((30, 3, 5), np.nan)
    out[tuple(index.T)] = table[:, 3]
    if len(table) != 450 or np.isnan(out).any():
        raise ValueError("the line-width file is incomplete")
    return out


def probe_readings() -> np.ndarray:
    """run, wafer, probe, month, day, operator, temperature, average, standard deviation."""
    rows = [line.split() for line in (DATA / "MPC61.DAT").read_text().splitlines()]
    table = np.array([r for r in rows if len(r) == 9 and r[0] in ("1", "2")], float)
    if len(table) != 300:
        raise ValueError("the probe file is incomplete")
    return table


def nested(x: np.ndarray) -> dict:
    """Split the variation into cassette to cassette, wafer to wafer, and place to place."""
    a, b, n = x.shape
    wafer, cassette = x.mean(2), x.mean((1, 2))
    ms = {
        "cassette": float(b * n * cassette.var(ddof=1)),
        "wafer": float(n * ((wafer - cassette[:, None]) ** 2).sum() / (a * (b - 1))),
        "site": float(((x - wafer[..., None]) ** 2).sum() / (a * b * (n - 1))),
    }
    parts = {
        "cassette": (ms["cassette"] - ms["wafer"]) / (b * n),
        "wafer": (ms["wafer"] - ms["site"]) / n,
        "site": ms["site"],
    }
    return {"mean_squares": ms, "variance": {k: max(0.0, v) for k, v in parts.items()}}


def textbook(x: np.ndarray) -> dict:
    """Limits from the spread inside a group. Right only if groups differ by nothing but luck."""
    a, b, n = x.shape
    means = x.mean((1, 2))
    half = 3 * math.sqrt(nested(x)["mean_squares"]["site"] / (b * n))
    return _limits(means, means.mean(), half)


def textbook_wafers(x: np.ndarray) -> dict:
    """The classic chart of averages and ranges, one point per wafer."""
    groups = x.reshape(-1, x.shape[2])
    return _limits(groups.mean(1), groups.mean(), A2 * float(np.ptp(groups, axis=1).mean()))


def individuals(means: np.ndarray) -> dict:
    """Limits from how much one cassette normally differs from the next."""
    return _limits(means, means.mean(), 3 * float(np.abs(np.diff(means)).mean()) / D2)


def _limits(points, centre, half) -> dict:
    stops = np.flatnonzero(np.abs(points - centre) > half)
    return {"centre": float(centre), "low": float(centre - half), "high": float(centre + half), "stops": stops.tolist()}


def ewma(means: np.ndarray, weight: float = 0.2, width: float = 2.962) -> dict:
    """A running average that forgets slowly, so small lasting drifts add up."""
    centre, sigma = float(means.mean()), float(np.abs(np.diff(means)).mean()) / D2
    level, path, half = centre, [], []
    for k, v in enumerate(means, 1):
        level = weight * v + (1 - weight) * level
        path.append(float(level))
        half.append(width * sigma * math.sqrt(weight / (2 - weight) * (1 - (1 - weight) ** (2 * k))))
    stops = [i for i, (p, h) in enumerate(zip(path, half, strict=True)) if abs(p - centre) > h]
    return {"centre": centre, "path": path, "half": half, "stops": stops}


# ---------- how long until a chart notices? All shifts are in standard deviations of a point. ----------
def wait_shewhart(shift: float, limit: float = 3.0) -> float:
    return 1 / float(norm.cdf(-limit - shift) + norm.sf(limit - shift))


def wait_ewma(shift: float, weight: float = 0.2, width: float = 2.962, cells: int = 201) -> float:
    """Cut the running average into small cells and solve for the average number of steps to get out."""
    edge = width * math.sqrt(weight / (2 - weight))
    step = 2 * edge / cells
    middle = -edge + step * (np.arange(cells) + 0.5)
    start = (1 - weight) * middle[:, None]
    move = norm.cdf((middle + step / 2 - start) / weight - shift) - norm.cdf((middle - step / 2 - start) / weight - shift)
    return float(np.linalg.solve(np.eye(cells) - move, np.ones(cells))[cells // 2])


def run_rules(z: np.ndarray) -> np.ndarray:
    """The four Western Electric rules on standardised points. z is (series, time)."""
    out = np.abs(z) > 3
    for side in (1, -1):
        for need, window, line in ((2, 3, 2), (4, 5, 1), (8, 8, 0)):
            hit = (side * z > line).astype(int)
            total = np.cumsum(hit, 1)
            recent = total.copy()
            recent[:, window:] -= total[:, :-window]
            out |= (recent >= need) & (hit == 1)
    return out


def wait_rules(shift: float, series: int = 40_000, seed: int = 1) -> float:
    """No neat formula for four rules at once, so watch many made-up lines until each one signals."""
    rng = np.random.default_rng(seed)
    waits = np.zeros(series)
    going, done, tail = np.arange(series), 0, np.zeros((series, 0))
    while len(going):
        z = np.concatenate([tail, rng.normal(shift, 1, (len(going), 200))], 1)
        alarms = run_rules(z)[:, tail.shape[1] :]
        found = alarms.any(1)
        waits[going[found]] = done + alarms[found].argmax(1) + 1
        going, tail, done = going[~found], z[~found, -7:], done + 200
    return float(waits.mean())


def probe_bias(table: np.ndarray) -> list[dict]:
    """How far each probe reads from the average of all five, on the same wafer in the same run."""
    out = []
    for probe in sorted(set(table[:, 2])):
        gaps = []
        for run in (1, 2):
            for wafer in sorted(set(table[:, 1])):
                same = table[(table[:, 0] == run) & (table[:, 1] == wafer)]
                by_probe = [same[same[:, 2] == p, 7].mean() for p in sorted(set(table[:, 2]))]
                gaps.append(float(same[same[:, 2] == probe, 7].mean() - np.mean(by_probe)))
        out.append({"probe": int(probe), "gaps": [round(g, 4) for g in gaps], "bias": float(np.mean(gaps)), "error": float(np.std(gaps, ddof=1) / math.sqrt(len(gaps)))})
    return out
