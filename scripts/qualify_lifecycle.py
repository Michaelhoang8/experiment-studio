"""Actual child-process deaths around SQLite commit, using labeled fixtures."""

import json
import subprocess
import sys
import tempfile
import time
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
from archive_fixture import fixture
from lab.archive import import_archive
from workbench.db import connect

CHILD = """
import json,sys,time
from pathlib import Path
from lab.archive import import_archive
database,source,pins,marker,phase=sys.argv[1:]
pins={k:tuple(v) for k,v in json.loads(pins).items()}
def checkpoint():
    Path(marker).write_text('ready',encoding='utf-8')
    while True: time.sleep(.1)
if phase=='before_commit':
    import_archive(database,Path(source),pins,before_commit=checkpoint)
else:
    import_archive(database,Path(source),pins)
    checkpoint()
"""


def main():
    results = []
    for phase in ("before_commit", "after_commit_before_ack"):
        with tempfile.TemporaryDirectory() as folder:
            database, source, pins = fixture(folder)
            marker = Path(folder) / "checkpoint.txt"
            process = subprocess.Popen(
                [
                    sys.executable,
                    "-c",
                    CHILD,
                    str(database),
                    str(source),
                    json.dumps(pins),
                    str(marker),
                    phase,
                ],
                cwd=ROOT,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
            try:
                deadline = time.monotonic() + 30
                while not marker.exists():
                    if process.poll() is not None:
                        raise RuntimeError(process.communicate()[1].decode())
                    if time.monotonic() >= deadline:
                        raise TimeoutError("Child did not reach commit checkpoint")
                    time.sleep(0.02)
                # Only this Popen-owned process is terminated; no shared preview.
                process.kill()
                process.communicate(timeout=10)
                with closing(connect(database)) as db:
                    before = db.execute("SELECT COUNT(*) FROM archive_arms").fetchone()[
                        0
                    ]
                    integrity = db.execute("PRAGMA integrity_check").fetchone()[0]
                assert before == (0 if phase == "before_commit" else 9)
                assert integrity == "ok"
                first = import_archive(database, source, pins)
                second = import_archive(database, source, pins)
                assert (
                    first == second and first["arms"] == 9 and first["experiments"] == 4
                )
                results.append(
                    {
                        "phase": phase,
                        "terminated_owned_pid": process.pid,
                        "rows_after_death": before,
                        "integrity_check": integrity,
                        "rows_after_retry": 9,
                        "repeat_import_same_report": True,
                    }
                )
            finally:
                if process.poll() is None:
                    process.kill()
                    process.communicate(timeout=10)
    report = {
        "status": "passed",
        "at": datetime.now(timezone.utc).isoformat(),
        "scope": "Real child process termination and SQLite recovery on nine controlled test arms. No publisher or browser evidence is substituted.",
        "cases": results,
    }
    (ROOT / "runtime").mkdir(exist_ok=True)
    (ROOT / "runtime/process-recovery.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(report))


if __name__ == "__main__":
    main()
