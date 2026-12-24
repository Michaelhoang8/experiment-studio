"""Work everything out once and pack it, with the page, into a single file.

python -m linewatch.build
"""

from __future__ import annotations

import base64
import json
import math
from pathlib import Path

import numpy as np

from . import core

HERE = Path(__file__).parent


def results() -> dict:
    x = core.line_widths()
    means = x.mean((1, 2))
    split = core.nested(x)
    v = split["variance"]
    # What an average of 15 readings really varies by, once cassettes and wafers are allowed to differ.
    spread = math.sqrt(v["cassette"] + v["wafer"] / 3 + v["site"] / 15)
    text = core.textbook(x)
    narrow = (text["high"] - text["low"]) / 2 / spread
    shifts = [round(s, 2) for s in np.arange(0, 3.01, 0.25)]
    waits = {
        "textbook": [core.wait_shewhart(s, narrow) for s in shifts],
        "individuals": [core.wait_shewhart(s) for s in shifts],
        "rules": [core.wait_rules(s) for s in shifts],
        "ewma": [core.wait_ewma(s) for s in shifts],
    }
    sites = x.mean((0, 1))
    left = x - sites
    return {
        "x": x.round(3).tolist(),
        "means": means.round(4).tolist(),
        "split": v,
        "spread": spread,
        "sites": sites.round(3).tolist(),
        "top_wider": int((x[:, :, 0] > x[:, :, 2]).sum()),
        "site_explained": 1 - core.nested(left)["mean_squares"]["site"] * 360 / 356 / split["mean_squares"]["site"],
        "charts": {
            "textbook": text,
            "individuals": core.individuals(means),
            "ewma": core.ewma(means),
        },
        "wafer_stops": len(core.textbook_wafers(x)["stops"]),
        "shifts": shifts,
        "waits": {k: [round(w, 2) for w in v] for k, v in waits.items()},
        "probes": core.probe_bias(core.probe_readings()),
    }


def main() -> None:
    data = results()
    (HERE / "results.json").write_text(json.dumps(data, separators=(",", ":")) + "\n", encoding="utf-8")
    font, text = (base64.b64encode((HERE / "page" / n).read_bytes()).decode() for n in ("font.woff2", "text.woff2"))
    page = (HERE / "page/source.html").read_text(encoding="utf-8")
    page = page.replace("@@FONT@@", font).replace("@@TEXT@@", text).replace("@@DATA@@", json.dumps(data, separators=(",", ":")))
    (HERE / "index.html").write_text(page, encoding="utf-8")
    print({k: len(c["stops"]) for k, c in data["charts"].items()}, data["wafer_stops"], data["split"], data["spread"], data["site_explained"], data["sites"])
    for k, w in data["waits"].items():
        print(k, w)


if __name__ == "__main__":
    main()
