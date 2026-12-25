"""Local-only HTTP adapter; no third-party runtime dependencies."""

import argparse
import json
import re
import sqlite3
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from .db import connect, initialize
from . import capabilities, ml_apps, services
from .validation import ValidationError, NotFoundError, ConflictError
from .json_input import decode, read_exact


def handler_for(database):
    class Handler(BaseHTTPRequestHandler):
        body_timeout = 15

        def setup(self):
            super().setup()
            self.connection.settimeout(15)

        def parse_request(self):
            if not super().parse_request():
                return False
            hosts = self.headers.get_all("Host", [])
            match = (
                re.fullmatch(
                    r"(?:localhost|127\.0\.0\.1|\[::1\])(?::([0-9]{1,5}))?",
                    hosts[0].strip(),
                    re.I,
                )
                if len(hosts) == 1
                else None
            )
            if (
                not match
                or match.group(1) is not None
                and not 1 <= int(match.group(1)) <= 65535
            ):
                self.close_connection = True
                self.reply(
                    400,
                    {
                        "error": "Use one loopback Host header: localhost, 127.0.0.1, or [::1]"
                    },
                )
                return False
            return True

        def do_PATCH(self):
            self.reply(404, {"error": "Not found"})

        do_PUT = do_PATCH
        do_DELETE = do_PATCH
        do_OPTIONS = do_PATCH

        def reply(self, status, body, content_type="application/json; charset=utf-8"):
            raw = (
                json.dumps(body).encode()
                if content_type.startswith("application/json")
                else body
            )
            try:
                self.send_response(status)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(raw)))
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Cache-Control", "no-store")
                self.send_header(
                    "Content-Security-Policy",
                    "default-src 'self'; script-src 'self'; style-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'",
                )
                self.end_headers()
                if self.command != "HEAD":
                    self.wfile.write(raw)
            except (BrokenPipeError, ConnectionResetError):
                self.close_connection = True

        def do_HEAD(self):
            self.do_GET()

        def do_GET(self):
            path = self.path.split("?", 1)[0]
            if path == "/api/state":
                db = connect(database)
                try:
                    self.reply(200, services.snapshot(db))
                finally:
                    db.close()
                return
            self.reply(404, {"error": "Not found"})

        def do_POST(self):
            # Custom header + JSON prevent browser cross-origin form submissions.
            if (
                self.headers.get("X-Workbench-Client") != "browser"
                or self.headers.get_content_type() != "application/json"
            ):
                self.reply(
                    403, {"error": "JSON requests require X-Workbench-Client: browser"}
                )
                return
            db = connect(database)
            try:
                if (
                    self.headers.get("Transfer-Encoding")
                    or len(self.headers.get_all("Content-Length", [])) != 1
                ):
                    raise ValidationError(
                        "Provide one Content-Length; transfer encoding is not supported"
                    )
                raw_length = self.headers.get("Content-Length", "")
                if not re.fullmatch(r"[0-9]{1,8}", raw_length):
                    raise ValidationError("A valid Content-Length is required")
                length = int(raw_length)
                limit = 16384
                if not 0 < length <= limit:
                    raise ValidationError(f"Request must contain 1–{limit} bytes")
                data = decode(
                    read_exact(self.rfile, length, self.connection, self.body_timeout)
                )
                if not isinstance(data, dict):
                    raise ValidationError("Expected a JSON object")
                if self.path == "/api/extensions/experiment-plan":
                    self.reply(200, capabilities.experiment_plan(data))
                    return
                if self.path == "/api/experiments":
                    self.reply(201, services.experiment_create(db, data))
                    return
                raise NotFoundError("Route not found")
            except TimeoutError:
                self.reply(408, {"error": "Request body timed out"})
            except NotFoundError as error:
                self.reply(404, {"error": str(error)})
            except ConflictError as error:
                self.reply(409, {"error": str(error)})
            except sqlite3.IntegrityError:
                self.reply(
                    409,
                    {
                        "error": "Record conflicts with existing data"
                    },
                )
            except (ValueError, UnicodeError) as error:
                self.reply(400, {"error": str(error)})
            except Exception:
                self.log_error("Unexpected server error")
                self.reply(500, {"error": "Unexpected server error"})
            finally:
                db.close()

    from lab.http import wrap_handler

    return wrap_handler(Handler, database)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--database", default="data/experiment-studio.db")
    args = parser.parse_args()
    initialize(args.database)
    from lab.archive import import_archive

    import_archive(args.database)
    server = ThreadingHTTPServer(("127.0.0.1", args.port), handler_for(args.database))
    print(f"Experiment Studio: http://127.0.0.1:{args.port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
