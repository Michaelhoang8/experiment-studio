import gzip
import json
import math
import sqlite3
import tempfile
import threading
import unittest
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path

from archive_fixture import fixture, populated
from lab.archive import (
    import_archive,
    validate_database,
    test_detail,
    summary,
    list_tests,
)
from lab.archive import METHOD_BINDING
from lab.plans import create_plan, revise_plan, get_plan, export_plan
from lab.statistics import (
    wilson,
    difference_interval,
    comparison_p,
    holm,
    allocation_diagnostic,
)
from portfolio.db import connect
from portfolio.validation import ConflictError, NotFoundError


class NumericalTests(unittest.TestCase):
    def test_wilson_known_boundary_and_symmetry(self):
        self.assertAlmostEqual(wilson(0, 100)[0], 0)
        self.assertAlmostEqual(wilson(0, 100)[1], 0.03699349820698568)
        for successes in (0, 1, 20, 50, 99, 100):
            lo, hi = wilson(successes, 100)
            reverse = wilson(100 - successes, 100)
            self.assertAlmostEqual(lo, 1 - reverse[1])
            self.assertAlmostEqual(hi, 1 - reverse[0])
            self.assertLessEqual(lo, successes / 100)
            self.assertGreaterEqual(hi, successes / 100)

    def test_newcombe_reverses_direction_and_family_interval_is_wider(self):
        a = difference_interval(120, 1000, 155, 1000, 0.05)
        b = difference_interval(155, 1000, 120, 1000, 0.05)
        self.assertAlmostEqual(a[0], -b[1])
        self.assertAlmostEqual(a[1], -b[0])
        family = difference_interval(120, 1000, 155, 1000, 0.05 / 4)
        self.assertLess(family[0], a[0])
        self.assertGreater(family[1], a[1])

    def test_sparse_fisher_and_degenerate_all_zero_are_finite(self):
        p, method = comparison_p(1, 10, 8, 10)
        self.assertAlmostEqual(p, 0.005477494641581329)
        self.assertIn("Fisher", method)
        self.assertEqual(comparison_p(0, 10, 0, 20)[0], 1)
        self.assertEqual(comparison_p(10, 10, 20, 20)[0], 1)
        self.assertEqual(
            comparison_p(150, 1000, 120, 1000)[0], comparison_p(120, 1000, 150, 1000)[0]
        )

    def test_holm_stepdown_ties_and_monotonicity(self):
        self.assertEqual(holm([0.01, 0.04, 0.03]), [0.03, 0.06, 0.06])
        self.assertEqual(holm([0.02, 0.02, 1]), [0.06, 0.06, 1])
        for values in ([], [math.nan], [True, 2], [-0.1]):
            with self.assertRaises(ValueError):
                holm(values)

    def test_count_boundaries_and_allocation_diagnostic(self):
        for count, total in (
            (True, 100),
            (0, False),
            (1, 0),
            (-1, 100),
            (101, 100),
            (0, 10**1000),
        ):
            with self.assertRaises(ValueError):
                wilson(count, total)
        self.assertEqual(allocation_diagnostic([100, 100])["p_value"], 1)
        self.assertTrue(allocation_diagnostic([900, 100])["flagged"])
        self.assertEqual(allocation_diagnostic([1, 1])["status"], "unavailable")


class ArchiveTests(unittest.TestCase):
    def test_atomic_failure_retry_and_preserved_legacy(self):
        with tempfile.TemporaryDirectory() as folder:
            database, source, pins = fixture(folder)
            with closing(connect(database)) as db:
                db.execute(
                    "INSERT INTO experiments(name,a_visitors,a_conversions,b_visitors,b_conversions) VALUES ('legacy',100,2,100,3)"
                )
                db.commit()
            with self.assertRaises(RuntimeError):
                import_archive(database, source, pins, fail_after=4)
            with closing(connect(database)) as db:
                self.assertEqual(
                    db.execute("SELECT COUNT(*) FROM archive_arms").fetchone()[0], 0
                )
                self.assertEqual(
                    db.execute("SELECT COUNT(*) FROM archive_meta").fetchone()[0], 0
                )
            first = import_archive(database, source, pins)
            self.assertEqual(first, import_archive(database, source, pins))
            with closing(connect(database)) as db:
                self.assertEqual(
                    db.execute("SELECT name FROM experiments").fetchone()[0], "legacy"
                )

    def test_source_hash_crc_and_count_rejection_leave_no_data(self):
        for kind in ("hash", "crc", "counts", "date", "extra_field"):
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as folder:
                mutate = None
                if kind == "counts":
                    mutate = lambda rows: rows[0].update(clicks="1001")
                if kind == "date":
                    mutate = lambda rows: rows[0].update(created_at="2014-02-31")
                database, source, pins = fixture(folder, mutate)
                path = source / "exploratory.csv.gz"
                if kind == "hash":
                    pins["exploratory"] = (pins["exploratory"][0], "0" * 64)
                if kind == "crc":
                    path.write_bytes(path.read_bytes()[:-3])
                if kind == "extra_field":
                    raw = gzip.decompress(path.read_bytes()) + b"bad,extra,row\n"
                    path.write_bytes(gzip.compress(raw))
                with self.assertRaises((ValueError, EOFError, OSError)):
                    import_archive(database, source, pins)
                with closing(connect(database)) as db:
                    self.assertEqual(
                        db.execute("SELECT COUNT(*) FROM archive_tests").fetchone()[0],
                        0,
                    )

    def test_any_arm_inclusive_notice_window_blocks_inference(self):
        with tempfile.TemporaryDirectory() as folder:
            database, _, _, _ = populated(folder)
            with closing(connect(database)) as db:
                for key in ("b", "c"):
                    result = test_detail(db, key * 24)
                    self.assertFalse(result["eligible"])
                    self.assertEqual(result["comparisons"], [])
                    self.assertTrue(
                        all(a["rate_interval"] is None for a in result["arms"])
                    )
                self.assertTrue(test_detail(db, "a" * 24)["eligible"])
                self.assertEqual(summary(db)["totals"]["notice_flagged"], 2)

    def test_exact_projection_mutations_fail_closed(self):
        for sql in (
            "UPDATE archive_arms SET clicks=9 WHERE uid='exploratory:1'",
            "UPDATE archive_tests SET risk=0 WHERE id='bbbbbbbbbbbbbbbbbbbbbbbb'",
            "DELETE FROM archive_arms WHERE uid='exploratory:1'",
            "UPDATE archive_meta SET value='{}' WHERE key='report'",
        ):
            with self.subTest(sql=sql), tempfile.TemporaryDirectory() as folder:
                database, _, _, report = populated(folder)
                with closing(connect(database)) as db:
                    db.execute(sql)
                    db.commit()
                with self.assertRaises((ValueError, KeyError)):
                    validate_database(database, report["fingerprint"])

    def test_search_literals_filters_and_unknown_id(self):
        with tempfile.TemporaryDirectory() as folder:
            database, _, _, _ = populated(folder)
            with closing(connect(database)) as db:
                self.assertEqual(list_tests(db, "%")["total"], 0)
                self.assertEqual(list_tests(db, quality="eligible")["total"], 2)
                self.assertEqual(list_tests(db, quality="notice")["total"], 2)
                self.assertEqual(
                    list_tests(db, quality="all", month="2014-02")["total"], 1
                )
                with self.assertRaises(ValueError):
                    list_tests(db, offset=True)
                with self.assertRaises(NotFoundError):
                    test_detail(db, "f" * 24)
                with self.assertRaises(ValueError):
                    test_detail(db, "a" * 24, "exploratory:9")

    def test_search_includes_later_package_headlines(self):
        with tempfile.TemporaryDirectory() as folder:
            database, _, _, _ = populated(
                folder,
                lambda rows: rows[1].update(headline="Distinctive later package"),
            )
            with closing(connect(database)) as db:
                result = list_tests(db, "Distinctive later")
                self.assertEqual(result["total"], 1)
                self.assertEqual(result["items"][0]["id"], "a" * 24)


class PlanTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.database, _, _, _ = populated(self.temp.name)
        self.data = {
            "id": "request_12345678",
            "specification": {
                "test_id": "a" * 24,
                "baseline_uid": "exploratory:1",
                "alpha": 0.05,
                "question": "Retrospective fixture comparison",
            },
        }

    def tearDown(self):
        self.temp.cleanup()

    def test_idempotency_conflict_and_exact_history(self):
        with closing(connect(self.database)) as db:
            first = create_plan(db, self.data)
            self.assertEqual(first, create_plan(db, self.data))
            changed = {
                **self.data,
                "specification": {**self.data["specification"], "alpha": 0.01},
            }
            with self.assertRaises(ConflictError):
                create_plan(db, changed)
            self.assertEqual(len(get_plan(db, first["id"])["history"]), 1)

    def test_concurrent_replay_and_revision_have_one_effect(self):
        barrier = threading.Barrier(8)

        def create(_):
            with closing(connect(self.database)) as db:
                barrier.wait()
                return create_plan(db, self.data)

        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(create, range(8)))
        self.assertTrue(all(r == results[0] for r in results))
        barrier = threading.Barrier(8)

        def revise(index):
            with closing(connect(self.database)) as db:
                barrier.wait()
                try:
                    revise_plan(
                        db,
                        self.data["id"],
                        {
                            "revision": 1,
                            "action": "revise",
                            "specification": {
                                **self.data["specification"],
                                "question": f"Writer {index}",
                            },
                        },
                    )
                    return "won"
                except ConflictError:
                    return "conflict"

        with ThreadPoolExecutor(max_workers=8) as pool:
            outcomes = list(pool.map(revise, range(8)))
        self.assertEqual(outcomes.count("won"), 1)
        with closing(connect(self.database)) as db:
            self.assertEqual(len(get_plan(db, self.data["id"])["history"]), 2)

    def test_freeze_reload_export_and_invalid_transitions(self):
        with closing(connect(self.database)) as db:
            create_plan(db, self.data)
            with self.assertRaises(ConflictError):
                export_plan(db, self.data["id"])
            revise_plan(db, self.data["id"], {"revision": 1, "action": "freeze"})
        with closing(connect(self.database)) as db:
            export = export_plan(db, self.data["id"])
            self.assertEqual(export["specification"]["status"], "frozen")
            self.assertEqual(
                export["analysis"]["input_sha256"],
                export["specification"]["payload"]["input_sha256"],
            )
            self.assertEqual(len(export["specification"]["history"]), 2)
            with self.assertRaises(ConflictError):
                revise_plan(db, self.data["id"], {"revision": 2, "action": "freeze"})
            with self.assertRaises(NotFoundError):
                get_plan(db, "unknown_1234")

    def test_ineligible_and_malformed_specifications_are_not_saved(self):
        for change in (
            {"test_id": "b" * 24, "baseline_uid": "exploratory:4"},
            {"alpha": True},
            {"alpha": 10**1000},
            {"question": []},
            {"question": ""},
            {"baseline_uid": None},
            {"baseline_uid": ""},
        ):
            with self.subTest(change=change), closing(connect(self.database)) as db:
                with self.assertRaises(ValueError):
                    create_plan(
                        db,
                        {
                            **self.data,
                            "specification": {**self.data["specification"], **change},
                        },
                    )
                self.assertEqual(
                    db.execute("SELECT COUNT(*) FROM analysis_plans").fetchone()[0], 0
                )

    def test_changed_analysis_implementation_blocks_freeze_and_export(self):
        with closing(connect(self.database)) as db:
            create_plan(db, self.data)
            with patch.dict(METHOD_BINDING, version="changed-test-implementation"):
                with self.assertRaises(ConflictError):
                    revise_plan(
                        db, self.data["id"], {"revision": 1, "action": "freeze"}
                    )
            revise_plan(db, self.data["id"], {"revision": 1, "action": "freeze"})
            with patch.dict(METHOD_BINDING, version="changed-test-implementation"):
                with self.assertRaises(ConflictError):
                    export_plan(db, self.data["id"])
