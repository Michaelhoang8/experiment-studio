"""Versioned retrospective specifications with transactionally durable history."""

import json
import re
from datetime import datetime, timezone

from portfolio.validation import ConflictError, NotFoundError
from .archive import canonical, digest, test_detail


def now():
    return datetime.now(timezone.utc).isoformat()


def specification(db, value):
    if not isinstance(value, dict) or set(value) != {
        "test_id",
        "baseline_uid",
        "alpha",
        "question",
    }:
        raise ValueError(
            "Specification requires exactly test_id, baseline_uid, alpha and question"
        )
    if not isinstance(value["test_id"], str) or not re.fullmatch(
        r"[a-f0-9]{24}", value["test_id"]
    ):
        raise ValueError("Invalid experiment identifier")
    if (
        not isinstance(value["baseline_uid"], str)
        or not 1 <= len(value["baseline_uid"]) <= 80
    ):
        raise ValueError("Invalid comparator identifier")
    question = value["question"]
    if not isinstance(question, str) or not 1 <= len(question.strip()) <= 1000:
        raise ValueError("Analysis question must contain 1–1,000 characters")
    result = test_detail(db, value["test_id"], value["baseline_uid"], value["alpha"])
    if not result["eligible"]:
        raise ValueError(
            "Excluded experiments cannot receive an inferential specification"
        )
    return {
        **value,
        "question": question.strip(),
        "archive_fingerprint": result["archive_fingerprint"],
        "input_sha256": result["input_sha256"],
        "family": [r["uid"] for r in result["comparisons"]],
        "methods": result["methods"],
        "method_binding": result["method_binding"],
        "kind": "retrospective",
    }


def get_plan(db, plan_id):
    row = db.execute("SELECT * FROM analysis_plans WHERE id=?", (plan_id,)).fetchone()
    if not row:
        raise NotFoundError("Analysis specification not found")
    result = dict(row)
    result["payload"] = json.loads(result["payload"])
    result["history"] = [
        {**dict(r), "payload": json.loads(r["payload"])}
        for r in db.execute(
            "SELECT * FROM analysis_events WHERE plan_id=? ORDER BY revision",
            (plan_id,),
        )
    ]
    return result


def create_plan(db, data):
    if (
        set(data) != {"id", "specification"}
        or not isinstance(data["id"], str)
        or not re.fullmatch(r"[a-zA-Z0-9_-]{8,80}", data["id"])
    ):
        raise ValueError("Provide an 8–80 character idempotency ID and specification")
    request_digest = digest(data)
    db.execute("BEGIN IMMEDIATE")
    try:
        existing = db.execute(
            "SELECT create_digest FROM analysis_plans WHERE id=?", (data["id"],)
        ).fetchone()
        if existing:
            if existing[0] != request_digest:
                raise ConflictError(
                    "This idempotency ID already belongs to different content"
                )
            result = get_plan(db, data["id"])
            db.rollback()
            return result
        payload = specification(db, data["specification"])
        stamp = now()
        db.execute(
            "INSERT INTO analysis_plans VALUES (?,?,1,'draft',?,?,?)",
            (data["id"], payload["test_id"], canonical(payload), request_digest, stamp),
        )
        db.execute(
            "INSERT INTO analysis_events VALUES (?,1,'created',?,?)",
            (data["id"], stamp, canonical(payload)),
        )
        db.commit()
        return get_plan(db, data["id"])
    except BaseException:
        db.rollback()
        raise


def revise_plan(db, plan_id, data):
    if set(data) not in (
        {"revision", "action"},
        {"revision", "action", "specification"},
    ):
        raise ValueError("Unknown revision fields")
    if type(data["revision"]) is not int or not 1 <= data["revision"] <= 1_000_000:
        raise ValueError("Expected a positive revision")
    if data["action"] not in ("revise", "freeze"):
        raise ValueError("Action must be revise or freeze")
    if (data["action"] == "revise") != ("specification" in data):
        raise ValueError("Only revise accepts a replacement specification")
    db.execute("BEGIN IMMEDIATE")
    try:
        existing = get_plan(db, plan_id)
        if existing["revision"] != data["revision"]:
            raise ConflictError("Revision changed; reload before editing")
        if existing["status"] == "frozen":
            raise ConflictError("Frozen retrospective specifications are immutable")
        payload = (
            specification(db, data["specification"])
            if data["action"] == "revise"
            else existing["payload"]
        )
        if payload["test_id"] != existing["test_id"]:
            raise ValueError("A specification cannot switch experiments")
        if data["action"] == "freeze":
            current = test_detail(
                db, payload["test_id"], payload["baseline_uid"], payload["alpha"]
            )
            if current["method_binding"] != payload["method_binding"]:
                raise ConflictError(
                    "Analysis implementation changed; revise the specification before freezing"
                )
        revision = existing["revision"] + 1
        status = "frozen" if data["action"] == "freeze" else "draft"
        db.execute(
            "UPDATE analysis_plans SET revision=?,status=?,payload=? WHERE id=?",
            (revision, status, canonical(payload), plan_id),
        )
        db.execute(
            "INSERT INTO analysis_events VALUES (?,?,?,?,?)",
            (plan_id, revision, data["action"], now(), canonical(payload)),
        )
        db.commit()
        return get_plan(db, plan_id)
    except BaseException:
        db.rollback()
        raise


def export_plan(db, plan_id):
    plan = get_plan(db, plan_id)
    if plan["status"] != "frozen":
        raise ConflictError("Freeze the retrospective specification before export")
    p = plan["payload"]
    result = test_detail(db, p["test_id"], p["baseline_uid"], p["alpha"])
    if (
        result["input_sha256"] != p["input_sha256"]
        or result["archive_fingerprint"] != p["archive_fingerprint"]
        or result["method_binding"] != p["method_binding"]
    ):
        raise ConflictError("Source or analysis implementation binding changed")
    return {
        "specification": plan,
        "analysis": result,
        "analysis_sha256": digest(result),
    }
