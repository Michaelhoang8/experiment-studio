import json
import tempfile
import threading
import unittest
from contextlib import closing
from http.server import ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from archive_fixture import populated
from workbench.server import handler_for


class ArchiveHTTPTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        cls.database, _, _, _ = populated(cls.folder.name)
        cls.server = ThreadingHTTPServer(
            ("127.0.0.1", 0), handler_for(cls.database)
        )
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()
        cls.folder.cleanup()

    def call(self, path, body=None, headers=None):
        options = {"Content-Type": "application/json", "X-Workbench-Client": "browser"}
        options.update(headers or {})
        data = (
            json.dumps(body).encode()
            if body is not None and not isinstance(body, bytes)
            else body
        )
        request = Request(self.base + path, data=data, headers=options)
        try:
            response = urlopen(request)
        except HTTPError as error:
            response = error
        with response:
            return response.status, dict(response.headers), response.read()

    def test_actual_json_filter_and_source_export_parity(self):
        status, _, raw = self.call("/api/archive")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(raw)["totals"]["arms"], 9)
        path = "/api/archive/experiments/" + "a" * 24
        status, _, raw = self.call(path + "?baseline=exploratory%3A2&alpha=0.01")
        exported, headers, data = self.call(
            path + "/export?baseline=exploratory%3A2&alpha=0.01"
        )
        self.assertEqual((status, exported), (200, 200))
        self.assertEqual(json.loads(raw), json.loads(data))
        self.assertEqual(
            headers["Content-Disposition"],
            'attachment; filename="experiment-analysis.json"',
        )
        self.assertEqual(json.loads(raw)["family_size"], 2)

    def test_duplicate_unknown_and_bounded_query_inputs(self):
        for query in (
            "?quality=eligible&quality=all",
            "?oops=1",
            "?offset=-1",
            "?offset=9999999",
            "?month=2014-99",
            "?q=" + "a" * 121,
            "?q=%FF",
        ):
            with self.subTest(query=query):
                status, _, _ = self.call("/api/archive/experiments" + query)
                self.assertEqual(status, 400)

    def test_malformed_and_hostile_post_inputs_never_become_500(self):
        valid = {
            "id": "http_specification",
            "specification": {
                "test_id": "a" * 24,
                "baseline_uid": "exploratory:1",
                "alpha": 0.05,
                "question": "Actual HTTP fixture",
            },
        }
        bodies = [
            b'{"id":"a","id":"b"}',
            b"{}{}",
            b"[]",
            b"null",
            b'{"x":NaN}',
            rb'{"x":"\ud800"}',
            b"x" * 16385,
        ]
        bodies += [
            {**valid, "specification": {**valid["specification"], "alpha": 10**1000}},
            {**valid, "specification": None},
            {**valid, "id": []},
        ]
        for body in bodies:
            with self.subTest(body=str(body)[:90]):
                status, _, _ = self.call("/api/archive/plans", body)
                self.assertEqual(status, 400)
        self.assertEqual(
            self.call("/api/archive/plans", valid, {"X-Workbench-Client": ""})[0], 403
        )

    def test_actual_persisted_plan_freeze_and_errors(self):
        specification = {
            "test_id": "a" * 24,
            "baseline_uid": "exploratory:1",
            "alpha": 0.05,
            "question": "<script>literal source-independent user text</script>",
        }
        payload = {"id": "http_versioned_1234", "specification": specification}
        status, _, raw = self.call("/api/archive/plans", payload)
        self.assertEqual(status, 201)
        first = json.loads(raw)
        self.assertEqual(first["revision"], 1)
        self.assertEqual(
            self.call(
                "/api/archive/plans/http_versioned_1234",
                {"revision": 0, "action": "freeze"},
            )[0],
            400,
        )
        self.assertEqual(
            self.call(
                "/api/archive/plans/http_versioned_1234",
                {"revision": 2, "action": "freeze"},
            )[0],
            409,
        )
        self.assertEqual(
            self.call("/api/archive/plans/http_versioned_1234/export")[0], 409
        )
        self.assertEqual(
            self.call(
                "/api/archive/plans/http_versioned_1234",
                {"revision": 1, "action": "freeze"},
            )[0],
            200,
        )
        status, headers, raw = self.call(
            "/api/archive/plans/http_versioned_1234/export"
        )
        self.assertEqual(status, 200)
        self.assertIn("attachment", headers["Content-Disposition"])
        frozen = json.loads(raw)
        self.assertEqual(
            frozen["specification"]["payload"]["question"], specification["question"]
        )
        self.assertEqual(len(frozen["specification"]["history"]), 2)
        self.assertEqual(
            self.call(
                "/api/archive/plans/http_versioned_1234",
                {"revision": 2, "action": "freeze"},
            )[0],
            409,
        )
        self.assertEqual(self.call("/api/archive/plans/unknown_1234")[0], 404)

    def test_static_paths_and_traversal(self):
        for path in (
            "/",
            "/calculator",
            "/lab.js",
            "/lab.css",
            "/calculator.css",
            "/calculator.js",
            "/fonts/passion-one-latin-700-normal.woff2",
        ):
            self.assertEqual(self.call(path)[0], 200)
        for path in (
            "/fonts/../lab/archive.py",
            "/api/archive/../source",
            "/archive/source/exploratory.csv.gz",
        ):
            self.assertEqual(self.call(path)[0], 404)
