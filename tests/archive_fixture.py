"""Controlled parser/lifecycle fixtures, distinct from publisher data."""

import csv
import gzip
import hashlib
import io
from pathlib import Path

from lab.archive import FIELDS, import_archive
from portfolio.db import initialize


def fixture(folder, mutate=None):
    source = Path(folder) / "source"
    source.mkdir()
    rows = []
    for test, dates in (
        ("a", ["2014-02-01"] * 3),
        ("b", ["2013-06-24", "2013-06-25"]),
        ("c", ["2014-01-10", "2014-01-11"]),
        ("d", ["2014-04-01"] * 2),
    ):
        for index, created in enumerate(dates):
            row = dict.fromkeys(FIELDS, "")
            row.update(
                {
                    "": str(len(rows) + 1),
                    "clickability_test_id": test * 24,
                    "created_at": created + " 12:00:00",
                    "headline": f"Controlled fixture {test}/{index}",
                    "eyecatcher_id": "image-1",
                    "impressions": "1000",
                    "clicks": str(20 + index * 10),
                }
            )
            rows.append(row)
    if mutate:
        mutate(rows)
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, FIELDS, lineterminator="\r\n")
    writer.writeheader()
    writer.writerows(rows)
    raw = output.getvalue().encode("utf-8")
    (source / "exploratory.csv.gz").write_bytes(gzip.compress(raw, mtime=0))
    pins = {"exploratory": (len(raw), hashlib.sha256(raw).hexdigest())}
    database = Path(folder) / "fixture.db"
    initialize(database)
    return database, source, pins


def populated(folder, mutate=None):
    database, source, pins = fixture(folder, mutate)
    report = import_archive(database, source, pins)
    return database, source, pins, report
