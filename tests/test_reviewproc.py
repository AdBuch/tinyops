"""Slot 2 (2026.51.1): Prozessauftrag der Review-Umgebung.

`Worker` hält den bestehenden Vertrag von IdeArea._env_worker fest (vor dem Umbau gegen den alten Code geschrieben):
Befehl, Arbeitsordner, Umgebung, Timeout, Exit-Code und die Abbildung auf Zustand, Log und Audit.
`Job` und `Run` prüfen den Auftrag in reviewproc.py ohne App, mit Ersatzprozess."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import reviewproc  # noqa: E402
import secretstore  # noqa: E402
import server  # noqa: E402

HAS_SH = bool(shutil.which("sh"))


def make_app():
    os.environ["TINYOPS_HOME"] = tempfile.mkdtemp()
    cfg = server.load_config(None)
    cfg["data_dir"] = tempfile.mkdtemp()
    a = server.App(cfg, True, {}, Path("/nonexistent/c.json"), watchdog=False)
    a.demo = False                     # der Worker soll den Befehl wirklich ausführen
    return a


VALS = {"name": "review-dlp-7", "port": 21007}


class Worker(unittest.TestCase):
    """Vertrag von _env_worker: was der Aufrufer nach dem Befehl speichert und protokolliert."""

    def setUp(self):
        self.a = make_app()
        self.dir = tempfile.mkdtemp()

    def work(self, cmd, action="up", key="run:7"):
        st = {"state": "startet" if action == "up" else "stoppt", "action": action, "cmd": cmd, "url": "", "ts": 1.0, "log": ""}
        self.a._renv_live.add(key)
        self.a._env_worker(key, cmd, self.dir, dict(VALS), st)
        self.assertNotIn(key, self.a._renv_live)                     # der Schlüssel wird immer freigegeben
        self.assertEqual(self.a.store.renv_get(key), st)              # derselbe Zustand liegt im Store
        return st

    def last_audit(self):
        return self.a.audit_log.rows(limit=1)[0]

    @unittest.skipUnless(HAS_SH, "braucht sh")
    def test_start_ok(self):
        st = self.work("echo hallo; echo fehler >&2")
        self.assertEqual((st["state"], st["rc"]), ("läuft", 0))
        self.assertEqual(st["log"], "hallo\nfehler")                  # stdout, dann stderr
        self.assertIn("done", st)
        au = self.last_audit()
        self.assertEqual((au["action"], au["target"], au["ok"], au["detail"]), ("review.env.up", "run:7", True, {"rc": 0}))

    @unittest.skipUnless(HAS_SH, "braucht sh")
    def test_stop_ok(self):
        st = self.work("true", action="down")
        self.assertEqual((st["state"], st["rc"]), ("gestoppt", 0))
        self.assertEqual(self.last_audit()["action"], "review.env.down")

    @unittest.skipUnless(HAS_SH, "braucht sh")
    def test_exit_code(self):
        st = self.work("echo kaputt; exit 3")
        self.assertEqual((st["state"], st["rc"], st["log"]), ("fehler", 3, "kaputt"))
        au = self.last_audit()
        self.assertEqual((au["ok"], au["detail"]), (False, {"rc": 3}))
        self.assertEqual(self.work("exit 2", action="down")["state"], "fehler")

    @unittest.skipUnless(HAS_SH, "braucht sh")
    def test_cwd_env_and_stdin(self):
        old = dict(os.environ)
        try:
            os.environ.update(TINYOPS_GITLAB_TOKEN="glpat-geheim", MEIN_PFAD="/ok")
            st = self.work('pwd; echo "$REVIEW_NAME $REVIEW_PORT $COMPOSE_PROJECT_NAME"; echo "[${TINYOPS_GITLAB_TOKEN}]"; '
                           'echo "$MEIN_PFAD"; cat; echo ende')
        finally:
            os.environ.clear()
            os.environ.update(old)
        lines = st["log"].splitlines()
        self.assertEqual(os.path.realpath(lines[0]), os.path.realpath(self.dir))
        self.assertEqual(lines[1:], ["review-dlp-7 21007 review-dlp-7", "[]", "/ok", "ende"])   # stdin leer, Secrets weg

    @unittest.skipUnless(HAS_SH, "braucht sh")
    def test_log_tail_and_scrub(self):
        secretstore.register("streng-geheim-123")
        st = self.work("i=1; while [ $i -le 60 ]; do echo zeile$i; i=$((i+1)); done; echo streng-geheim-123")
        lines = st["log"].splitlines()
        self.assertEqual(len(lines), 40)                              # nur die letzten 40 Zeilen
        self.assertEqual(lines[0], "zeile22")
        self.assertNotIn("streng-geheim-123", st["log"])
        st = self.work("i=0; while [ $i -lt 30 ]; do printf '%0200d\\n' 0; i=$((i+1)); done")
        self.assertEqual(len(st["log"]), 4000)                        # und höchstens 4000 Zeichen

    def test_call_contract(self):
        """Argumente an subprocess.run: sh -c, Ordner, Timeout 30 min, kein stdin, Text, Umgebung über child_env."""
        seen = {}

        def fake(argv, **kw):
            seen.update(kw, argv=argv)
            return subprocess.CompletedProcess(argv, 0, "aus\n", "")
        with mock.patch("shutil.which", return_value="/bin/sh"), mock.patch("subprocess.run", side_effect=fake):
            st = self.work("make up")
        self.assertEqual(seen["argv"], ["/bin/sh", "-c", "make up"])
        self.assertEqual((seen["cwd"], seen["timeout"], seen["stdin"], seen["capture_output"], seen["text"]),
                         (self.dir, 1800, subprocess.DEVNULL, True, True))
        self.assertEqual((seen["env"]["REVIEW_NAME"], seen["env"]["REVIEW_PORT"], seen["env"]["COMPOSE_PROJECT_NAME"]),
                         ("review-dlp-7", "21007", "review-dlp-7"))
        self.assertEqual((st["state"], st["log"]), ("läuft", "aus"))

    def test_timeout(self):
        with mock.patch("shutil.which", return_value="/bin/sh"), \
                mock.patch("subprocess.run", side_effect=subprocess.TimeoutExpired("sh", 1800)):
            st = self.work("sleep 9999")
        self.assertEqual((st["state"], st["rc"], st["log"]), ("fehler", 124, "Nach 30 Minuten abgebrochen."))

    def test_start_fails(self):
        with mock.patch("shutil.which", return_value="/bin/sh"), mock.patch("subprocess.run", side_effect=OSError("kein Zugriff")):
            st = self.work("x")
        self.assertEqual((st["state"], st["rc"], st["log"]), ("fehler", 126, "kein Zugriff"))

    def test_without_sh(self):
        with mock.patch("shutil.which", return_value=None), mock.patch("subprocess.run") as run:
            st = self.work("x", action="down")
        run.assert_not_called()
        self.assertEqual((st["state"], st["rc"]), ("fehler", 127))
        self.assertIn("braucht tinyops «sh»", st["log"])

    def test_demo_runs_nothing(self):
        self.a.demo = True
        with mock.patch("subprocess.run") as run:
            st = self.work("rm -rf /")
        run.assert_not_called()
        self.assertEqual((st["state"], st["rc"], st["log"]), ("läuft", 0, "Demo: Befehl nicht ausgeführt:\nrm -rf /"))

    def test_store_error_still_frees_key(self):
        with mock.patch("shutil.which", return_value="/bin/sh"), \
                mock.patch("subprocess.run", return_value=subprocess.CompletedProcess([], 0, "", "")), \
                mock.patch.object(self.a.store, "renv_set", side_effect=RuntimeError("db")):
            self.a._renv_live.add("run:8")
            with self.assertRaises(RuntimeError):
                self.a._env_worker("run:8", "x", self.dir, dict(VALS), {"action": "up"})
        self.assertNotIn("run:8", self.a._renv_live)


class Job(unittest.TestCase):
    """Der Auftrag ohne App: aus Befehl, Ordner und Werten der Umgebung."""

    def test_job_for(self):
        job = reviewproc.job_for("docker compose up", "/r", {"name": "review-x", "port": 21000, "url": "egal"})
        self.assertEqual(job, reviewproc.Job(cmd="docker compose up", cwd="/r", timeout=1800,
                                             env={"REVIEW_NAME": "review-x", "REVIEW_PORT": 21000, "COMPOSE_PROJECT_NAME": "review-x"}))
        with self.assertRaises(Exception):
            job.cmd = "anders"                                         # unveränderlich


class FakeRunner:
    """Ersatzprozess: merkt sich den Aufruf und liefert ein vorgegebenes Ergebnis oder wirft."""

    def __init__(self, rc=0, out="", err="", exc=None):
        self.rc, self.out, self.err, self.exc, self.calls = rc, out, err, exc, []

    def __call__(self, argv, **kw):
        self.calls.append((argv, kw))
        if self.exc:
            raise self.exc
        return subprocess.CompletedProcess(argv, self.rc, self.out, self.err)


class Run(unittest.TestCase):
    """reviewproc.run mit Ersatzprozess: Start, Stop, Exit-Code, Timeout, Umgebung."""

    JOB = reviewproc.Job(cmd="make up", cwd="/r", env={"REVIEW_NAME": "n", "REVIEW_PORT": 21000}, timeout=5)

    def run_job(self, runner, job=None, sh="/bin/sh"):
        return reviewproc.run(job or self.JOB, runner=runner, which=lambda name: sh if name == "sh" else None)

    def test_start_and_output(self):
        r = FakeRunner(out="a\n", err="b\n")
        self.assertEqual(self.run_job(r), (0, "a\nb\n"))
        argv, kw = r.calls[0]
        self.assertEqual(argv, ["/bin/sh", "-c", "make up"])
        self.assertEqual((kw["cwd"], kw["timeout"], kw["stdin"], kw["capture_output"], kw["text"]), ("/r", 5, subprocess.DEVNULL, True, True))

    def test_stop_is_just_another_job(self):
        r = FakeRunner()
        self.assertEqual(self.run_job(r, reviewproc.Job(cmd="make down", cwd="/r")), (0, ""))
        self.assertEqual((r.calls[0][0][2], r.calls[0][1]["timeout"]), ("make down", 1800))

    def test_exit_code_and_missing_output(self):
        self.assertEqual(self.run_job(FakeRunner(rc=3, out=None, err="kaputt")), (3, "kaputt"))

    def test_timeout(self):
        self.assertEqual(self.run_job(FakeRunner(exc=subprocess.TimeoutExpired("sh", 5))), (124, "Nach 30 Minuten abgebrochen."))

    def test_start_fails(self):
        self.assertEqual(self.run_job(FakeRunner(exc=OSError("nicht ausführbar"))), (126, "nicht ausführbar"))

    def test_without_sh(self):
        r = FakeRunner()
        rc, out = self.run_job(r, sh=None)
        self.assertEqual((rc, r.calls), (127, []))
        self.assertIn("«sh»", out)

    def test_env_without_secrets(self):
        old = dict(os.environ)
        try:
            os.environ.update(TINYOPS_GITLAB_TOKEN="glpat-geheim", TINYOPS_ACCESS_TOKEN="x", MEIN_PFAD="/ok")
            r = FakeRunner()
            self.run_job(r)
        finally:
            os.environ.clear()
            os.environ.update(old)
        env = r.calls[0][1]["env"]
        self.assertNotIn("TINYOPS_GITLAB_TOKEN", env)
        self.assertNotIn("TINYOPS_ACCESS_TOKEN", env)
        self.assertEqual((env["MEIN_PFAD"], env["REVIEW_NAME"], env["REVIEW_PORT"]), ("/ok", "n", "21000"))

    @unittest.skipUnless(HAS_SH, "braucht sh")
    def test_real_process(self):
        d = tempfile.mkdtemp()
        rc, out = reviewproc.run(reviewproc.Job(cmd='echo "$REVIEW_NAME"; pwd; exit 4', cwd=d, env={"REVIEW_NAME": "echt"}))
        lines = out.splitlines()
        self.assertEqual((rc, lines[0], os.path.realpath(lines[1])), (4, "echt", os.path.realpath(d)))

    @unittest.skipUnless(HAS_SH, "braucht sh")
    def test_real_timeout(self):
        rc, out = reviewproc.run(reviewproc.Job(cmd="sleep 5", cwd=tempfile.gettempdir(), timeout=0.3))
        self.assertEqual(rc, 124)


if __name__ == "__main__":
    unittest.main()
