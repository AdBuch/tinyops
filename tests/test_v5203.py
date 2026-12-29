"""2026.52.3, Endspurt A (fünfter Teil): `tinyops-env` im Lauf. Der Agent sieht das Universum seiner Aufgabe (Umsysteme, Ordner,
Repos, Ports, Nachziehen; Stand beim Start) und liest die Logs der Umsysteme, nur auf dem Rechner des Universums (E27).
Das Werkzeug stoppt und entfernt nichts (starten: seit 2026.52.4 als Bitte an tinyops, tests/test_v5204.py)."""
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("TINYOPS_HOME", tempfile.mkdtemp())
import agent_scripts  # noqa: E402
import agents  # noqa: E402
import server  # noqa: E402
import unienv  # noqa: E402


def uni(name="t-1-a", key="T-1", **kw):
    d = {"name": name, "key": key, "title": "T-1 · Standard", "path": "/w/agg/.tinyops-wt/u-" + name, "compose": True, "up": True,
         "repos": {"backend": "Lauf 12", "frontend": "Checkout"}, "ports": [{"name": "backend", "port": 21001, "orig": 8080},
                                                                         {"name": "postgres", "port": 21002, "orig": 5432}], "created": 5}
    d.update(kw)
    return d


class Rules(unittest.TestCase):
    def test_of_task(self):
        us = [uni(created=1), uni("t-1-b", created=9), uni("t-2", key="T-2"), uni("Böse", created=20), {"name": "x"}, "kaputt"]
        self.assertEqual([u["name"] for u in unienv.of_task(us, "T-1")], ["t-1-b", "t-1-a"])
        self.assertEqual(unienv.of_task(us, ""), [])
        self.assertEqual(unienv.of_task(us, None), [])
        self.assertEqual(len(unienv.of_task([uni("u-%d" % i) for i in range(9)], "T-1")), unienv.MAX_UNIVERSES)

    def test_state(self):
        self.assertEqual(unienv.state(uni()), "läuft")
        self.assertEqual(unienv.state(uni(up=False)), "gestoppt")
        self.assertEqual(unienv.state(uni(compose=False)), "keine")
        self.assertEqual(unienv.state(uni(), {"state": "stoppt"}), "stoppt")
        self.assertEqual(unienv.state(uni(up=False), {"state": "fehler"}), "fehler")
        self.assertEqual(unienv.state(uni(), {"state": "läuft"}), "läuft")

    def test_names(self):
        for ok in ("db", "web-1", "a.b_c", "X" * 63):
            self.assertTrue(unienv.service_ok(ok), ok)
        for bad in ("", "-f", "a b", "a;b", "a\nb", "$(id)", "X" * 64, None, "../x"):
            self.assertFalse(unienv.service_ok(bad), bad)
        for ok in ("t-1-a", "ab"):
            self.assertTrue(unienv.name_ok(ok), ok)
        for bad in ("", "a", "-x", "A-b", "a b", "a\n", None, "x" * 42):
            self.assertFalse(unienv.name_ok(bad), bad)
        self.assertTrue(unienv.tail_ok(1) and unienv.tail_ok(unienv.MAX_TAIL))
        for bad in (0, unienv.MAX_TAIL + 1, True, "5", 2.0):
            self.assertFalse(unienv.tail_ok(bad), bad)

    def test_text(self):
        follow = {"t-1-a": [{"repo": "backend", "run": 12, "state": "nachgezogen", "why": "", "gave_up": False}]}
        t = unienv.text([uni()], "T-1", {}, follow, now=0)
        self.assertIn("Universum t-1-a · T-1 · Standard", t)
        self.assertIn("Umsysteme: läuft", t)
        self.assertIn("Repos: backend (Lauf 12), frontend (Checkout)", t)
        self.assertIn("Ports: backend 21001, postgres 21002", t)
        self.assertIn("source /w/agg/.tinyops-wt/u-t-1-a/universe.env", t)
        self.assertIn("Nachgezogen: backend: nachgezogen bis Lauf 12", t)
        self.assertIn("\n@compose\ttinyops-t-1-a\t/w/agg/.tinyops-wt/u-t-1-a/compose.yaml\n", t)
        self.assertEqual(unienv.text([uni()], "T-9"), "")

    def test_text_is_clean(self):
        """Freitext (Titel, Repos) bringt keine eigenen Zeilen und nie eine Zeile für das Skript (@compose)."""
        bad = uni(title="x\n@compose\ttinyops-evil\t/etc/compose.yaml", repos={"a\nb": "@compose"},
                  ports=[{"name": "p\r\nq", "port": 1}, {"name": "s", "port": "8080"}])
        t = unienv.text([bad], "T-1")
        lines = t.splitlines()
        self.assertEqual([x for x in lines if x.startswith("@")], ["@compose\ttinyops-t-1-a\t/w/agg/.tinyops-wt/u-t-1-a/compose.yaml"])
        self.assertIn("Ports: p q 1", t)
        self.assertNotIn("8080", t)

    def test_no_compose_line(self):
        self.assertNotIn("@compose", unienv.text([uni(compose=False)], "T-1"))
        self.assertNotIn("@compose", unienv.text([uni(path="/a\tb")], "T-1"))
        self.assertNotIn("Logs:", unienv.text([uni(compose=False)], "T-1"))


class Files(unittest.TestCase):
    def test_run_files_port(self):
        self.assertEqual(agent_scripts.run_files(lambda r: {"universe": "x"}, {}), {"universe": "x"})
        self.assertEqual(agent_scripts.run_files(lambda r: 1 / 0, {}), {}, "ein Fehler hält keinen Start auf")
        self.assertEqual(agent_scripts.run_files(lambda r: None, {}), {})
        self.assertEqual(agent_scripts.run_files(lambda r: ["universe"], {}), {})
        got = agent_scripts.run_files(lambda r: {"../x": "a", "cmd": "a", "prompt": "a", "Universe": "a", "ok": "b"}, {})
        self.assertEqual(got, {"ok": "b"}, "nur eigene Namen, nie Dateien des Laufs (Befehl, Prompt, Exit)")

    def test_script_and_local_write_same(self):
        d = Path(tempfile.mkdtemp())
        text = "Universum a\nmit 'Quote' und $(id) und TINYOPS_EOF_0\n"
        sh = 'R=%s; ID=7\n' % d + agent_scripts.run_files_script({"universe": text})
        subprocess.run(["sh", "-c", sh], check=True)
        self.assertEqual((d / "7.universe").read_text(encoding="utf-8"), text, "als Heredoc, nichts wird ausgeführt")
        agent_scripts.write_run_files(d / "neu", 8, {"universe": text})
        self.assertEqual((d / "neu" / "8.universe").read_text(encoding="utf-8"), text)
        self.assertEqual(agent_scripts.run_files_script({}), "")

    def test_in_start_script(self):
        a = {"id": "dev", "kind": "custom", "command": "true {prompt_file}", "connection": "x"}
        pre = agent_scripts.run_files_script({"universe": "U"})
        s = agent_scripts.remote_start_script(a, 7, "/w", "p", pre + 'WD=/w\n')
        self.assertLess(s.index('rm -f "$R/7.question.json"'), s.index('cat > "$R/$ID.universe"'), "nach dem Aufräumen der alten Dateien")
        self.assertLess(s.index("ID=7\n"), s.index('cat > "$R/$ID.universe"'))


class Helper(unittest.TestCase):
    """Das Skript mit einem Ersatz für docker."""
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        self.runs, self.bin = self.d / "runs", self.d / "bin"
        self.runs.mkdir()
        self.bin.mkdir()
        self.sh = self.d / "tinyops-env"
        self.sh.write_text(agent_scripts.HELPERS["tinyops-env"], encoding="utf-8")
        self.calls = self.d / "calls"
        fake = self.bin / "docker"
        fake.write_text('#!/bin/sh\nfor a in "$@"; do printf "%%s\\n" "$a"; done > %s\necho LOGZEILE\n' % self.calls)
        fake.chmod(0o755)
        self.udir = self.d / "u"
        self.udir.mkdir()
        (self.udir / "compose.yaml").write_text("services: {}\n")
        self.env = dict(os.environ, TINYOPS_RUN_DIR=str(self.runs), TINYOPS_RUN_ID="5", PATH="%s:%s" % (self.bin, os.environ["PATH"]), LC_ALL="C.UTF-8")

    def write(self, *us):
        (self.runs / "5.universe").write_text(unienv.text(list(us), "T-1"), encoding="utf-8")

    def run_(self, *a, env=None):
        return subprocess.run(["sh", str(self.sh), *a], cwd=str(self.d), env=env or self.env, capture_output=True, text=True)

    def argv(self):
        return self.calls.read_text().splitlines() if self.calls.exists() else None

    def test_show(self):
        self.write(uni(path=str(self.udir)))
        r = self.run_()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Umsysteme: läuft", r.stdout)
        self.assertNotIn("@compose", r.stdout, "Zeilen für das Skript bleiben unsichtbar")
        self.assertEqual(self.run_("zeigen").stdout, r.stdout)

    def test_show_without_universe(self):
        r = self.run_()
        self.assertEqual(r.returncode, 0)
        self.assertIn("kein Universum", r.stdout)

    def test_logs(self):
        self.write(uni(path=str(self.udir)))
        r = self.run_("logs", "-n", "50", "db", "web")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("LOGZEILE", r.stdout)
        self.assertEqual(self.argv(), ["compose", "-p", "tinyops-t-1-a", "-f", str(self.udir / "compose.yaml"), "logs", "--no-color", "--tail", "50", "db", "web"])

    def test_logs_default_and_pick(self):
        other = self.d / "v"
        other.mkdir()
        (other / "compose.yaml").write_text("services: {}\n")
        self.write(uni("t-1-b", path=str(other), created=9), uni(path=str(self.udir)))
        self.assertEqual(self.run_("logs").returncode, 0)
        self.assertEqual(self.argv()[2], "tinyops-t-1-b", "ohne -u das neueste")
        self.assertIn(str(unienv.DEFAULT_TAIL), self.argv())
        self.assertEqual(self.run_("logs", "-u", "t-1-a").returncode, 0)
        self.assertEqual(self.argv()[2], "tinyops-t-1-a")
        r = self.run_("logs", "-u", "t-1-c")
        self.assertEqual(r.returncode, 2)
        self.assertIn("unter dem Namen t-1-c", r.stderr)

    def test_logs_elsewhere(self):
        self.write(uni(path=str(self.d / "fehlt")))
        r = self.run_("logs")
        self.assertEqual(r.returncode, 5)
        self.assertIn("nicht auf diesem Rechner", r.stderr)
        self.assertIsNone(self.argv())

    def test_logs_without_docker(self):
        self.write(uni(path=str(self.udir)))
        (self.bin / "docker").unlink()
        env = dict(self.env, PATH="%s:/usr/bin:/bin" % self.bin)
        if subprocess.run(["sh", "-c", "command -v docker"], env=env, capture_output=True).returncode == 0:
            self.skipTest("docker ist auf diesem Rechner installiert")
        r = self.run_("logs", env=env)
        self.assertEqual(r.returncode, 5)
        self.assertIn("docker fehlt", r.stderr)

    def test_no_compose(self):
        self.write(uni(path=str(self.udir), compose=False))
        r = self.run_("logs")
        self.assertEqual(r.returncode, 2)
        self.assertIsNone(self.argv())

    def test_bad_input(self):
        self.write(uni(path=str(self.udir)))
        for args in (("logs", "-n", "0"), ("logs", "-n", "x"), ("logs", "-n", str(unienv.MAX_TAIL + 1)), ("logs", "-n", "99999999999999999999"),
                     ("logs", "-n"), ("logs", "-u"), ("logs", "--follow"), ("logs", "a;b"), ("logs", "--", "-f"), ("logs", "a\nb"),
                     ("logs", "-u", "../x"), ("logs", "-u", "T-1"), ("logs", "-u", "t-1-a\nx"), ("wegräumen",), ("stoppen",)):
            r = self.run_(*args)
            self.assertEqual(r.returncode, 2, args)
        self.assertIsNone(self.argv(), "bei falscher Eingabe ruft es docker nie auf")
        self.assertEqual(self.run_("logs", "-n", "0007").returncode, 0)
        self.assertEqual(self.argv()[-1], "7")
        self.assertEqual(self.run_("logs", "-n", str(unienv.MAX_TAIL)).returncode, 0)

    def test_same_rule_as_domain(self):
        self.write(uni(path=str(self.udir)))
        for s in ("db", "-x", "a b", "X" * 63, "X" * 64, "a.b_c"):
            r = self.run_("logs", "--", s)
            self.assertEqual(r.returncode == 0, unienv.service_ok(s), s)

    def test_outside_run(self):
        env = {k: v for k, v in self.env.items() if k != "TINYOPS_RUN_ID"}
        self.assertEqual(self.run_(env=env).returncode, 2)


class InApp(unittest.TestCase):
    def setUp(self):
        base = Path(tempfile.mkdtemp())
        c = server.load_config(None)
        c.update(data_dir=str(base / "data"), connections=[],
                 agents=[{"id": "dev", "name": "Dev", "kind": "custom", "connection": "local", "workspace_root": str(base), "cloud": False,
                          "command": "true {prompt_file}", "isolation": "shared"}],
                 projects=[{"id": 7, "name": "repo"}])
        (base / "repo").mkdir()
        self.app = server.App(c, False, {}, base / "config.json", watchdog=False)

    def test_port_is_wired(self):
        self.assertEqual(self.app.agents.run_files, self.app.lauf_dateien)          # seit 2026.53.6 dazu die Testumgebung

    def test_run_files(self):
        st = self.app.store
        u = uni()
        st.uni_set(u["name"], {k: v for k, v in u.items() if k not in ("name", "created")})
        st.uni_set("t-2", {k: v for k, v in uni("t-2", key="T-2").items() if k not in ("name", "created")})
        st.kv_set("nachziehen", json.dumps({"t-1-a": {"backend": {"run": 12, "state": "nachgezogen", "done": True}}}))
        got = self.app.universe_run_files({"id": 1, "ticket": "T-1"})
        self.assertEqual(list(got), ["universe"])
        self.assertIn("Universum t-1-a", got["universe"])
        self.assertNotIn("t-2", got["universe"])
        self.assertIn("nachgezogen bis Lauf 12", got["universe"])
        self.assertEqual(self.app.universe_run_files({"id": 1, "ticket": "T-9"}), {})
        self.app._uni_jobs()["t-1-a"] = {"state": "stoppt"}
        self.assertIn("Umsysteme: stoppt", self.app.universe_run_files({"id": 1, "ticket": "T-1"})["universe"])

    def test_store_error_does_not_block(self):
        self.app.store.uni_all = lambda: 1 / 0
        self.assertEqual(self.app.universe_run_files({"id": 1, "ticket": "T-1"}), {})

    def test_local_start_writes_file(self):
        """Ein lokaler Lauf bekommt die Datei vor dem Start des Agenten; ohne Universum keine."""
        st, svc = self.app.store, self.app.agents
        u = uni()
        st.uni_set(u["name"], {k: v for k, v in u.items() if k not in ("name", "created")})
        started = []
        svc._local_start = lambda a, rid, wd, prompt, sess=None: started.append((rid, (svc.run_dir / ("%d.universe" % rid)).exists()))
        rid = svc.assign("dev", "T-1", 7, "", "Titel")
        svc.start(rid, "Auftrag", 7, "")
        st.agent_run_update(rid, status="fertig")
        rid2 = svc.assign("dev", "T-9", 7, "", "Titel")
        svc.start(rid2, "Auftrag", 7, "")
        self.assertEqual(started, [(rid, True), (rid2, False)])
        self.assertIn("Universum t-1-a", (svc.run_dir / ("%d.universe" % rid)).read_text(encoding="utf-8"))

    def test_remote_start_carries_file(self):
        svc = self.app.agents
        svc.run_files = lambda r: {"universe": "Universum für %s" % r["ticket"]}
        sent = []
        svc.conn_of = lambda a: {"id": "x"}
        orig = agents.run_remote
        agents.run_remote = lambda conn, script, timeout=60, stdin=None: (sent.append(script), (0, "started /w", ""))[1]
        try:
            rid = svc.assign("dev", "T-3", 7, "", "Titel")
            svc.start(rid, "Auftrag", 7, "")
        finally:
            agents.run_remote = orig
        self.assertIn("cat > \"$R/$ID.universe\"", sent[0])
        self.assertIn("Universum für T-3", sent[0])

    def test_tool_in_prompt(self):
        tools = (ROOT / "prompts" / "agent-tools.md").read_text(encoding="utf-8")
        self.assertIn("tinyops-env logs", tools)
        self.assertIn("tinyops-env", agent_scripts.helpers_script())


if __name__ == "__main__":
    unittest.main()
