"""Atomic, hash-bound ingestion and read-only projections of the public archive."""

import csv
import gzip
import hashlib
import io
import json
import re
import sqlite3
from contextlib import closing
from datetime import date
from pathlib import Path

import scipy

from portfolio.db import connect
from portfolio.validation import NotFoundError
from .statistics import analyze

ROOT = Path(__file__).resolve().parents[1]
PINS = {
    "exploratory": (
        14260949,
        "8368313b060f4015a0c6fb34e6d788163cee29554144aba9390b14922eb9d8ce",
    ),
    "holdout": (
        14174776,
        "93832660b831aca16bbe314c60dba4a6815b0a5f9cdded1217671cfbfa5186ea",
    ),
    "confirmatory": (
        66517697,
        "b2a88288c88f2b67d40413c9bdbebe79a1c0b5d9a9354180549f59f3bfff685f",
    ),
}
FIELDS = [
    "",
    "created_at",
    "updated_at",
    "clickability_test_id",
    "excerpt",
    "headline",
    "lede",
    "slug",
    "eyecatcher_id",
    "impressions",
    "clicks",
    "significance",
    "first_place",
    "winner",
    "share_text",
    "square",
    "test_week",
]
POLICY = {
    "version": 1,
    "risk_start": "2013-06-25",
    "risk_end": "2014-01-10",
    "notice_sha256": "9f4a41be0ff399ce9c841cff2a2b9894389064a6ce47cab5e827731066ae3a53",
}


def canonical(value):
    return json.dumps(
        value,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
        allow_nan=False,
    )


def digest(value):
    return hashlib.sha256(canonical(value).encode("utf-8")).hexdigest()


FINGERPRINT = digest({"pins": PINS, "policy": POLICY, "projection": 1})
METHOD_BINDING = {
    "version": "aggregate-inference-v1",
    "scipy": scipy.__version__,
    "source_sha256": {
        name: hashlib.sha256(
            (ROOT / name).read_bytes().replace(b"\r\n", b"\n")
        ).hexdigest()
        for name in ("lab/statistics.py", "lab/archive.py")
    },
}
SCHEMA = """
CREATE TABLE IF NOT EXISTS archive_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS archive_tests (
 id TEXT PRIMARY KEY, partition TEXT NOT NULL, created_date TEXT NOT NULL,
 arm_count INTEGER NOT NULL, impressions INTEGER NOT NULL, clicks INTEGER NOT NULL,
 risk INTEGER NOT NULL, blockers TEXT NOT NULL, headline TEXT NOT NULL,
 input_sha256 TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS archive_arms (
 uid TEXT PRIMARY KEY, test_id TEXT NOT NULL REFERENCES archive_tests(id),
 partition TEXT NOT NULL, ordinal INTEGER NOT NULL, publisher_index TEXT NOT NULL,
 created_at TEXT NOT NULL, headline TEXT NOT NULL, image_id TEXT NOT NULL,
 impressions INTEGER NOT NULL, clicks INTEGER NOT NULL, raw_json TEXT NOT NULL,
 UNIQUE(partition, ordinal)
);
CREATE INDEX IF NOT EXISTS archive_arms_test ON archive_arms(test_id, ordinal);
CREATE INDEX IF NOT EXISTS archive_tests_date ON archive_tests(created_date, id);
CREATE TABLE IF NOT EXISTS analysis_plans (
 id TEXT PRIMARY KEY, test_id TEXT NOT NULL REFERENCES archive_tests(id),
 revision INTEGER NOT NULL, status TEXT NOT NULL CHECK(status IN ('draft','frozen')),
 payload TEXT NOT NULL, create_digest TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS analysis_events (
 plan_id TEXT NOT NULL REFERENCES analysis_plans(id), revision INTEGER NOT NULL,
 action TEXT NOT NULL, at TEXT NOT NULL, payload TEXT NOT NULL,
 PRIMARY KEY(plan_id, revision)
);
"""


class HashedReader(io.RawIOBase):
    """Hash the exact decompressed bytes consumed by the CSV parser, once."""

    def __init__(self, raw, limit):
        self.raw = raw
        self.limit = limit
        self.size = 0
        self.hash = hashlib.sha256()

    def readable(self):
        return True

    def readinto(self, buffer):
        chunk = self.raw.read(len(buffer))
        self.size += len(chunk)
        if self.size > self.limit:
            raise ValueError("Archive exceeds pinned byte bound")
        self.hash.update(chunk)
        buffer[: len(chunk)] = chunk
        return len(chunk)


def projection_digest(grouped):
    ordered = sorted(
        (arm for arms in grouped.values() for arm in arms), key=lambda arm: arm["uid"]
    )
    result = hashlib.sha256()
    for arm in ordered:
        result.update((canonical(arm) + "\n").encode("utf-8"))
    return result.hexdigest()


def arm_projection(partition, ordinal, raw):
    if set(raw) != set(FIELDS) or None in raw.values():
        raise ValueError("Unexpected archive fields or incomplete CSV record")
    if not re.fullmatch(r"[a-f0-9]{24}", raw["clickability_test_id"]):
        raise ValueError("Invalid publisher experiment identifier")
    for key in ("impressions", "clicks"):
        if not re.fullmatch(r"[0-9]{1,9}", raw[key]):
            raise ValueError("Malformed aggregate count")
    n, c = int(raw["impressions"]), int(raw["clicks"])
    if n > 100_000_000 or c > n:
        raise ValueError("Invalid aggregate counts")
    # The source clock has no documented timezone. Retain it, use only its date.
    date.fromisoformat(raw["created_at"][:10])
    return {
        "uid": f"{partition}:{ordinal}",
        "test_id": raw["clickability_test_id"],
        "partition": partition,
        "ordinal": ordinal,
        "publisher_index": raw[""],
        "created_at": raw["created_at"],
        "headline": raw["headline"],
        "image_id": raw["eyecatcher_id"],
        "impressions": n,
        "clicks": c,
        "raw_json": canonical(raw),
    }


def project_test(arms):
    dates = [a["created_at"][:10] for a in arms]
    risk = any(POLICY["risk_start"] <= d <= POLICY["risk_end"] for d in dates)
    blockers = []
    if risk:
        blockers.append("publisher_notice_window")
    if len(arms) < 2:
        blockers.append("fewer_than_two_arms")
    if any(a["impressions"] == 0 for a in arms):
        blockers.append("zero_impressions")
    if any(not a["headline"].strip() for a in arms):
        blockers.append("missing_headline")
    if any(not a["image_id"].strip() for a in arms):
        blockers.append("missing_image_identifier")
    if len(arms) > 20:
        raise ValueError("Archive experiment exceeds the declared 20-arm bound")
    if len({a["partition"] for a in arms}) != 1:
        raise ValueError("Experiment crosses publisher partitions")
    return {
        "id": arms[0]["test_id"],
        "partition": arms[0]["partition"],
        "created_date": min(dates),
        "arm_count": len(arms),
        "impressions": sum(a["impressions"] for a in arms),
        "clicks": sum(a["clicks"] for a in arms),
        "risk": int(risk),
        "blockers": canonical(blockers),
        "headline": arms[0]["headline"],
        "input_sha256": digest(arms),
    }


def insert_dict(db, table, value):
    names = list(value)
    db.execute(
        f"INSERT INTO {table} ({','.join(names)}) VALUES ({','.join('?' for _ in names)})",
        list(value.values()),
    )


def import_archive(
    database,
    source=ROOT / "archive/source",
    pins=None,
    fail_after=None,
    before_commit=None,
):
    """Commit all three partitions or none. Existing imports are validated, never replaced."""
    pins = PINS if pins is None else pins
    fingerprint = (
        FINGERPRINT
        if pins == PINS
        else digest({"fixture_pins": pins, "policy": POLICY})
    )
    with closing(connect(database)) as db:
        db.executescript(SCHEMA)
        db.execute("BEGIN IMMEDIATE")
        try:
            existing = db.execute(
                "SELECT value FROM archive_meta WHERE key='fingerprint'"
            ).fetchone()
            if existing:
                if existing[0] != fingerprint:
                    raise ValueError("Archive fingerprint conflict; use a new database")
                db.rollback()
                return validate_database(database, fingerprint)
            if db.execute("SELECT COUNT(*) FROM archive_arms").fetchone()[0]:
                raise ValueError("Unbound archive rows exist")
            grouped = {}
            sources = []
            row_count = 0
            for partition, (expected_size, expected_hash) in pins.items():
                with gzip.open(source / f"{partition}.csv.gz", "rb") as raw:
                    hashed = HashedReader(raw, expected_size)
                    text = io.TextIOWrapper(
                        io.BufferedReader(hashed), encoding="utf-8", newline=""
                    )
                    reader = csv.DictReader(text)
                    if reader.fieldnames != FIELDS:
                        raise ValueError("Publisher header changed")
                    for ordinal, raw in enumerate(reader, 1):
                        arm = arm_projection(partition, ordinal, raw)
                        grouped.setdefault(arm["test_id"], []).append(arm)
                        row_count += 1
                        if fail_after is not None and row_count >= fail_after:
                            raise RuntimeError("Injected ingestion interruption")
                    if (
                        hashed.size != expected_size
                        or hashed.hash.hexdigest() != expected_hash
                    ):
                        raise ValueError("Publisher source hash mismatch")
                sources.append(
                    {
                        "partition": partition,
                        "bytes": hashed.size,
                        "sha256": expected_hash,
                    }
                )
            for arms in grouped.values():
                insert_dict(db, "archive_tests", project_test(arms))
                for arm in arms:
                    insert_dict(db, "archive_arms", arm)
            report = {
                "fingerprint": fingerprint,
                "sources": sources,
                "experiments": len(grouped),
                "arms": row_count,
                "policy": POLICY,
                "projection_sha256": projection_digest(grouped),
            }
            db.executemany(
                "INSERT INTO archive_meta VALUES (?,?)",
                [("fingerprint", fingerprint), ("report", canonical(report))],
            )
            if before_commit is not None:
                before_commit()
            db.commit()
        except BaseException:
            db.rollback()
            raise
    return validate_database(database, fingerprint)


def validate_database(database, expected=FINGERPRINT):
    """Rebuild projections from retained source rows and check every exposed field.

    SQLite is owned by this local process; this check is not a guard against a
    different process mutating the database between requests.
    """
    with closing(connect(database)) as db:
        row = db.execute(
            "SELECT value FROM archive_meta WHERE key='fingerprint'"
        ).fetchone()
        if not row or row[0] != expected:
            raise ValueError("Missing or mismatched archive fingerprint")
        report = json.loads(
            db.execute("SELECT value FROM archive_meta WHERE key='report'").fetchone()[
                0
            ]
        )
        grouped = {}
        last = {}
        for row in db.execute("SELECT * FROM archive_arms ORDER BY partition, ordinal"):
            stored = dict(row)
            partition, ordinal = stored["partition"], stored["ordinal"]
            if ordinal != last.get(partition, 0) + 1:
                raise ValueError("Archive source ordinals are not contiguous")
            last[partition] = ordinal
            projected = arm_projection(
                partition, ordinal, json.loads(stored["raw_json"])
            )
            if projected != stored:
                raise ValueError("Archive arm projection is corrupt")
            grouped.setdefault(stored["test_id"], []).append(stored)
        tests = {r["id"]: dict(r) for r in db.execute("SELECT * FROM archive_tests")}
        if tests != {key: project_test(arms) for key, arms in grouped.items()}:
            raise ValueError("Archive experiment projection is corrupt")
        if report.get("projection_sha256") != projection_digest(grouped):
            raise ValueError("Archive projection digest is corrupt")
        if expected == FINGERPRINT and report.get("sources") != [
            {"partition": name, "bytes": size, "sha256": sha}
            for name, (size, sha) in PINS.items()
        ]:
            raise ValueError("Archive publisher source inventory is corrupt")
        if (
            report["fingerprint"] != expected
            or report["experiments"] != len(tests)
            or report["arms"] != sum(last.values())
            or report["policy"] != POLICY
        ):
            raise ValueError("Archive metadata is corrupt")
        # Every raw row is bound to the exact publisher byte stream at ingestion.
        # The independent oracle additionally re-parses the committed sources.
        return report


def test_detail(db, test_id, baseline=None, alpha=0.05):
    row = db.execute("SELECT * FROM archive_tests WHERE id=?", (test_id,)).fetchone()
    if not row:
        raise NotFoundError("Experiment not found")
    test = dict(row)
    arms = [
        dict(r)
        for r in db.execute(
            "SELECT * FROM archive_arms WHERE test_id=? ORDER BY ordinal", (test_id,)
        )
    ]
    for arm in arms:
        raw = json.loads(arm.pop("raw_json"))
        arm["editor_selected"] = raw["winner"]
        arm["source_fields"] = raw
    result = analyze(
        arms,
        arms[0]["uid"] if baseline is None else baseline,
        alpha,
        json.loads(test["blockers"]),
    )
    result["experiment"] = test
    result["archive_fingerprint"] = db.execute(
        "SELECT value FROM archive_meta WHERE key='fingerprint'"
    ).fetchone()[0]
    result["input_sha256"] = test["input_sha256"]
    result["method_binding"] = METHOD_BINDING
    result["baseline_policy"] = (
        "Default is first source row, not an inferred control or observed winner"
    )
    return result


def summary(db):
    report = json.loads(
        db.execute("SELECT value FROM archive_meta WHERE key='report'").fetchone()[0]
    )
    report["totals"] = dict(
        db.execute(
            "SELECT COUNT(*) experiments, SUM(arm_count) arms, SUM(impressions) impressions, SUM(clicks) clicks, SUM(risk) notice_flagged, SUM(blockers='[]') eligible FROM archive_tests"
        ).fetchone()
    )
    report["months"] = [
        dict(r)
        for r in db.execute(
            "SELECT SUBSTR(created_date,1,7) month, COUNT(*) experiments, SUM(risk) flagged, SUM(blockers='[]') eligible FROM archive_tests GROUP BY month ORDER BY month"
        )
    ]
    report["quality"] = [
        dict(r)
        for r in db.execute(
            "SELECT blockers, COUNT(*) experiments FROM archive_tests GROUP BY blockers ORDER BY experiments DESC"
        )
    ]
    report["partitions"] = [
        dict(r)
        for r in db.execute(
            "SELECT partition, COUNT(*) experiments, SUM(arm_count) arms, SUM(impressions) impressions, SUM(clicks) clicks FROM archive_tests GROUP BY partition"
        )
    ]
    return report


def list_tests(db, query="", partition="all", quality="eligible", month="", offset=0):
    if not isinstance(query, str) or len(query) > 120:
        raise ValueError("Search is limited to 120 characters")
    if partition not in (*PINS, "all") or quality not in (
        "all",
        "eligible",
        "excluded",
        "notice",
    ):
        raise ValueError("Unknown archive filter")
    if month and not re.fullmatch(r"20[0-9]{2}-(?:0[1-9]|1[0-2])", month):
        raise ValueError("Month must be YYYY-MM")
    if type(offset) is not int or not 0 <= offset <= 100_000:
        raise ValueError("Offset must be an integer from 0 to 100,000")
    clauses, values = ["1=1"], []
    if query:
        clauses.append(
            "(id IN (SELECT test_id FROM archive_arms WHERE headline LIKE ? ESCAPE '\\') OR id=?)"
        )
        escaped = query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        values += [f"%{escaped}%", query]
    if partition != "all":
        clauses.append("partition=?")
        values.append(partition)
    if month:
        clauses.append("SUBSTR(created_date,1,7)=?")
        values.append(month)
    clauses += {
        "all": [],
        "eligible": ["blockers='[]'"],
        "excluded": ["blockers!='[]'"],
        "notice": ["risk=1"],
    }[quality]
    where = " AND ".join(clauses)
    total = db.execute(
        f"SELECT COUNT(*) FROM archive_tests WHERE {where}", values
    ).fetchone()[0]
    items = [
        dict(r)
        for r in db.execute(
            f"SELECT * FROM archive_tests WHERE {where} ORDER BY created_date DESC,id LIMIT 40 OFFSET ?",
            [*values, offset],
        )
    ]
    return {"total": total, "offset": offset, "items": items}
