"""Loopback HTTP surface for the archive workbench; everything else goes to the calculator."""

import json
import re
import sqlite3
from contextlib import closing
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from workbench.db import connect
from workbench.json_input import decode, read_exact
from workbench.validation import ConflictError, NotFoundError
from . import archive, plans

WEB = Path(__file__).resolve().parents[1] / "web"


def single_query(path, allowed):
    if len(path) > 2048:
        raise ValueError("URL exceeds 2,048 characters")
    parsed = parse_qs(
        urlsplit(path).query,
        keep_blank_values=True,
        encoding="utf-8",
        errors="strict",
        max_num_fields=12,
    )
    if set(parsed) - set(allowed) or any(len(v) != 1 for v in parsed.values()):
        raise ValueError("Unknown or duplicate query parameter")
    return {key: value[0] for key, value in parsed.items()}


def wrap_handler(base, database):
    class ArchiveHandler(base):
        def respond_export(self, payload, filename):
            raw = json.dumps(
                payload, ensure_ascii=False, indent=2, allow_nan=False
            ).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header(
                "Content-Disposition", f'attachment; filename="{filename}"'
            )
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(raw)

        def archive_error(self, error):
            if isinstance(error, (BrokenPipeError, ConnectionResetError)):
                self.close_connection = True
            elif isinstance(error, ConflictError):
                self.reply(409, {"error": str(error)})
            elif isinstance(error, NotFoundError):
                self.reply(404, {"error": str(error)})
            elif isinstance(error, TimeoutError):
                self.reply(408, {"error": "Request body timed out"})
            elif isinstance(error, (ValueError, UnicodeError)):
                self.reply(400, {"error": str(error)})
            elif isinstance(error, sqlite3.OperationalError):
                self.reply(
                    503,
                    {"error": "Archive unavailable; build the local database first"},
                )
            else:
                self.log_error("Unexpected archive error: %s", type(error).__name__)
                self.reply(500, {"error": "Unexpected archive error"})

        def do_GET(self):
            path = urlsplit(self.path).path
            static = {
                "/": ("index.html", "text/html; charset=utf-8"),
                "/lab.js": ("app.js", "text/javascript; charset=utf-8"),
                "/lab.css": ("style.css", "text/css; charset=utf-8"),
                "/calculator": ("calculator.html", "text/html; charset=utf-8"),
                "/calculator.css": ("calculator.css", "text/css; charset=utf-8"),
                "/calculator.js": ("calculator.js", "text/javascript; charset=utf-8"),
                **{
                    f"/fonts/{font.name}": (f"fonts/{font.name}", "font/woff2")
                    for font in WEB.glob("fonts/*.woff2")
                },
            }
            if path in static:
                name, mime = static[path]
                return self.reply(200, (WEB / name).read_bytes(), mime)
            if not path.startswith("/api/archive"):
                return super().do_GET()
            try:
                with closing(connect(database)) as db:
                    db.execute("BEGIN")
                    if path == "/api/archive":
                        single_query(self.path, ())
                        return self.reply(200, archive.summary(db))
                    if path == "/api/archive/experiments":
                        q = single_query(
                            self.path, ("q", "partition", "quality", "month", "offset")
                        )
                        offset = q.get("offset", "0")
                        if not re.fullmatch(r"[0-9]{1,6}", offset):
                            raise ValueError("Invalid offset")
                        return self.reply(
                            200,
                            archive.list_tests(
                                db,
                                q.get("q", ""),
                                q.get("partition", "all"),
                                q.get("quality", "eligible"),
                                q.get("month", ""),
                                int(offset),
                            ),
                        )
                    match = re.fullmatch(
                        r"/api/archive/experiments/([a-f0-9]{24})(/export)?", path
                    )
                    if match:
                        q = single_query(self.path, ("baseline", "alpha"))
                        if q.get("alpha", "0.05") not in ("0.01", "0.05", "0.1"):
                            raise ValueError("Invalid alpha")
                        report = archive.test_detail(
                            db,
                            match[1],
                            q.get("baseline"),
                            float(q.get("alpha", "0.05")),
                        )
                        if match[2]:
                            return self.respond_export(
                                report, "experiment-analysis.json"
                            )
                        return self.reply(200, report)
                    match = re.fullmatch(
                        r"/api/archive/plans/([A-Za-z0-9_-]{8,80})(/export)?", path
                    )
                    if match:
                        single_query(self.path, ())
                        if match[2]:
                            return self.respond_export(
                                plans.export_plan(db, match[1]), "frozen-analysis.json"
                            )
                        return self.reply(200, plans.get_plan(db, match[1]))
                    if path == "/api/archive/plans":
                        single_query(self.path, ())
                        rows = [
                            dict(r)
                            for r in db.execute(
                                "SELECT id,test_id,revision,status,created_at,json_extract(payload,'$.question') AS question FROM analysis_plans ORDER BY created_at DESC LIMIT 100"
                            )
                        ]
                        return self.reply(200, {"items": rows, "limit": 100})
                    raise NotFoundError("Route not found")
            except Exception as error:
                self.archive_error(error)

        def do_POST(self):
            if not self.path.startswith("/api/archive"):
                return super().do_POST()
            try:
                if (
                    self.headers.get("X-Workbench-Client") != "browser"
                    or self.headers.get_content_type() != "application/json"
                ):
                    return self.reply(
                        403,
                        {"error": "JSON requests require X-Workbench-Client: browser"},
                    )
                if (
                    self.headers.get("Transfer-Encoding")
                    or len(self.headers.get_all("Content-Length", [])) != 1
                ):
                    raise ValueError(
                        "Provide one Content-Length without transfer encoding"
                    )
                length = self.headers.get("Content-Length", "")
                if (
                    not re.fullmatch(r"[0-9]{1,5}", length)
                    or not 1 <= int(length) <= 16384
                ):
                    raise ValueError("Body must contain 1–16,384 bytes")
                data = decode(
                    read_exact(
                        self.rfile, int(length), self.connection, self.body_timeout
                    )
                )
                if not isinstance(data, dict):
                    raise ValueError("Expected a JSON object")
                with closing(connect(database)) as db:
                    if self.path == "/api/archive/plans":
                        return self.reply(201, plans.create_plan(db, data))
                    match = re.fullmatch(
                        r"/api/archive/plans/([A-Za-z0-9_-]{8,80})", self.path
                    )
                    if match:
                        return self.reply(200, plans.revise_plan(db, match[1], data))
                    raise NotFoundError("Route not found")
            except Exception as error:
                self.archive_error(error)

    return ArchiveHandler
