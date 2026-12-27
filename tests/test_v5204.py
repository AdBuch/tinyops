"""2026.52.4, Endspurt A (sechster Teil): `tinyops-env starten`. Ein Agent auf dem Rechner von tinyops bittet, die Umsysteme des
Universums seiner Aufgabe zu starten; tinyops startet wie «Starten» unter Universen und antwortet (E27). Nur starten, nur das
Universum der eigenen Aufgabe, nur lokale Läufe, höchstens drei Starts je Lauf. Stoppen und Entfernen bleiben bei dir."""
import inspect
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("TINYOPS_HOME", tempfile.mkdtemp())
import agent_scripts  # noqa: E402
import server  # noqa: E402
import unienv  # noqa: E402
from common import UserError  # noqa: E402


def uni(name="t-1-a", key="T-1", **kw):
    d = {"name": name, "key": key, "title": "T-1 · Standard", "path": "/w/u-" + name, "compose": True, "up": False,
         "repos": {"backend": "Lauf 12"}, "ports": [{"name": "backend", "port": 21001}], "created": 5}
    d.update(kw)
    return d


def req(k=1, name="", reason="Integrationstests"):
    return {"id": k, "action": "starten", "universe": name, "reason": reason}


class Rules(unittest.TestCase):
    def test_parse_request(self):
        p = unienv.parse_request(json.dumps({"id": 2, "action": "starten", "universe": "t-1-a", "reason": "x\n@compose", "ts": 1}))
        self.assertEqual(p, {"id": 2, "action": "starten", "universe": "t-1-a", "reason": "x @compose"})
        self.assertEqual(unienv.parse_request('{"id": 1, "action": "starten"}')["universe"], "")
        for bad in ("", None, "kaputt", "[1]", '{"id": 0, "action": "starten"}', '{"id": true, "action": "starten"}',
                    '{"id": "1", "action": "starten"}', '{"id": 1, "action": "stoppen"}', '{"id": 1, "action": "entfernen"}',
                    '{"id": 1, "action": "starten", "universe": "../x"}', '{"id": 1000, "action": "starten"}'):
            self.assertIsNone(unienv.parse_request(bad), bad)

    def test_pick(self):
        mine = [uni("t-1-b", compose=False, created=9), uni()]
        self.assertEqual(unienv.pick(mine, "")[0]["name"], "t-1-a", "ohne Namen das neueste mit Umsystemen")
        self.assertEqual(unienv.pick(mine, "t-1-a")[0]["name"], "t-1-a")
        u, why = unienv.pick(mine, "t-1-b")
        self.assertIsNone(u)
        self.assertIn("keine Umsysteme", why)
        u, why = unienv.pick(mine, "t-2")
        self.assertIsNone(u)
        self.assertIn("gehört nicht zu dieser Aufgabe", why)
        self.assertIn("kein Universum", unienv.pick([], "")[1])

    def test_start_then_ok(self):
        mine = [uni()]
        e, rep, start = unienv.step(req(1), None, mine, {}, now=100, local=True)
        self.assertEqual((rep, start), (None, "t-1-a"))
        self.assertEqual(e, {"done": 0, "starts": 1, "pending": {"id": 1, "name": "t-1-a", "since": 100}})
        e, rep, start = unienv.step(req(1), e, mine, {"t-1-a": {"state": "startet"}}, now=130)
        self.assertEqual((rep, start), (None, None), "fährt noch: warten, kein zweiter Start")
        self.assertIn("pending", e)
        e, rep, start = unienv.step(req(1), e, mine, {"t-1-a": {"state": "läuft"}}, now=160)   # Auftrag fertig, Eintrag noch nicht
        self.assertEqual(rep[0], 1)
        self.assertTrue(rep[1].startswith("ok\n"), rep)
        self.assertEqual(e, {"done": 1, "starts": 1})
        self.assertEqual(unienv.step(req(1), e, mine, {}, now=170)[1:], (None, None), "dieselbe Bitte nur einmal")

    def test_start_failed_or_gone(self):
        e = unienv.step(req(1), None, [uni()], {}, now=0, local=True)[0]
        _, rep, _ = unienv.step(None, e, [uni()], {"t-1-a": {"state": "fehler"}}, now=10)
        self.assertTrue(rep[1].startswith("fehler\n"))
        self.assertIn("Start fehlgeschlagen", rep[1])
        _, rep, _ = unienv.step(None, e, [], {}, now=10)
        self.assertIn("gibt es nicht mehr", rep[1])
        _, rep, _ = unienv.step(None, e, [uni()], {"t-1-a": {"state": "startet"}}, now=unienv.WAIT_MAX + 1)
        self.assertTrue(rep[1].startswith("fehler\n"), "nach WAIT_MAX gilt die Bitte als fehlgeschlagen")

    def test_rejections(self):
        e, rep, start = unienv.step(req(1, "t-9"), None, [uni()], {}, local=True)
        self.assertIsNone(start)
        self.assertTrue(rep[1].startswith("abgelehnt\n"))
        self.assertEqual(e["done"], 1)
        _, rep, start = unienv.step(req(1), None, [uni(up=True)], {}, local=True)
        self.assertIsNone(start)
        self.assertIn("laufen schon", rep[1])
        self.assertTrue(rep[1].startswith("ok\n"))
        _, rep, start = unienv.step(req(1), None, [uni()], {"t-1-a": {"state": "stoppt"}}, local=True)
        self.assertIsNone(start)
        self.assertIn("stoppt gerade", rep[1])
        _, rep, start = unienv.step(req(4), {"done": 3, "starts": unienv.MAX_STARTS}, [uni()], {}, local=True)
        self.assertIsNone(start, "höchstens MAX_STARTS je Lauf")
        self.assertIn("frag mit tinyops-ask", rep[1])
        self.assertEqual(unienv.step(None, None, [uni()], {}), ({"done": 0, "starts": 0}, None, None))

    def test_only_local_runs(self):
        """Review vom 27.12.: die Regel «nur Agenten auf dem Rechner von tinyops» steht in unienv, nicht im Adapter."""
        e, rep, start = unienv.step(req(1), None, [uni()], {}, local=False)
        self.assertIsNone(start)
        self.assertTrue(rep[1].startswith("abgelehnt\n"))
        self.assertIn("nur für Agenten auf dem Rechner von tinyops", rep[1])
        self.assertEqual(e, {"done": 1, "starts": 0})
        self.assertIsNone(unienv.step(req(1), None, [uni()], {})[2], "ohne Angabe gilt: nicht lokal")
        self.assertEqual(unienv.step(req(1), None, [uni()], {}, local=True)[2], "t-1-a")

    def test_reply_is_two_clean_lines(self):
        _, rep, _ = unienv.step(req(1, ""), None, [uni(name="t-1-a", compose=False)], {}, local=True)
        lines = rep[1].splitlines()
        self.assertEqual(len(lines), 2)
        self.assertIn(lines[0], unienv.STATES)

    def test_start_failed_does_not_count(self):
        e = unienv.step(req(2), {"done": 1, "starts": 1}, [uni()], {}, local=True)[0]
        e, rep = unienv.start_failed(e, "Läuft schon. Kurz warten.")
        self.assertEqual(e, {"done": 2, "starts": 1, "unsent": [2, rep[1]]})
        self.assertTrue(rep[1].startswith("fehler\n"))
        self.assertEqual(rep[0], 2)
        self.assertEqual(unienv.start_failed({"done": 1}, "x"), ({"done": 1}, None))

    def test_unsent_reply_goes_out_first(self):
        """Review vom 27.12. (3. Runde): eine festgehaltene Antwort kommt bei jedem Schritt wieder, bis sie als geschrieben gilt."""
        e, rep = unienv.start_failed(unienv.step(req(2), {"done": 1, "starts": 1}, [uni()], {}, local=True)[0], "x")
        again = unienv.step(req(2), e, [uni()], {}, local=True)
        self.assertEqual(again, (e, rep, None), "auch nach einem Neustart: dieselbe Antwort, kein Start")
        self.assertEqual(unienv.sent(e), {"done": 2, "starts": 1})
        self.assertEqual(unienv.step(req(2), unienv.sent(e), [uni()], {}, local=True)[1:], (None, None))

    def test_load(self):
        self.assertEqual(unienv.load(None), {})
        self.assertEqual(unienv.load("kaputt"), {})
        self.assertEqual(unienv.load('{"5": {"done": 1}, "6": 3}'), {"5": {"done": 1}})


class Files(unittest.TestCase):
    def test_read_and_reply(self):
        d = Path(tempfile.mkdtemp())
        self.assertEqual(agent_scripts.read_run_file(d, 3, unienv.REQ), "")
        (d / "3.envreq").write_text("x" * 9000)
        self.assertEqual(len(agent_scripts.read_run_file(d, 3, unienv.REQ)), 4000)
        self.assertTrue(agent_scripts.write_run_reply(d, 3, "envres.1", "ok\nText"))
        self.assertEqual((d / "3.envres.1").read_text(), "ok\nText\n")
        self.assertFalse((d / "3.envres.1.tmp").exists())
        self.assertFalse(agent_scripts.write_run_reply(d / "fehlt", 3, "envres.1", "ok"))

    def test_reserved(self):
        got = agent_scripts.run_files(lambda r: {"envreq": "x", "envres": "x", "envn": "x", "universe": "u"}, {})
        self.assertEqual(got, {"universe": "u"}, "die App schreibt nie Bitte oder Antwort beim Start")


class Helper(unittest.TestCase):
    """Das Skript, mit tinyops als Ersatz (ein Thread, der die Antwort schreibt)."""
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        self.runs = self.d / "runs"
        self.runs.mkdir()
        self.sh = self.d / "tinyops-env"
        self.sh.write_text(agent_scripts.HELPERS["tinyops-env"], encoding="utf-8")
        self.udir = self.d / "u"
        self.udir.mkdir()
        (self.udir / "compose.yaml").write_text("services: {}\n")
        self.env = dict(os.environ, TINYOPS_RUN_DIR=str(self.runs), TINYOPS_RUN_ID="5", LC_ALL="C.UTF-8")

    def write(self, *us):
        (self.runs / "5.universe").write_text(unienv.text(list(us), "T-1"), encoding="utf-8")

    def run_(self, *a, answer=None):
        if answer:
            def tinyops():
                for _ in range(100):
                    p = unienv.parse_request(agent_scripts.read_run_file(self.runs, 5, unienv.REQ))
                    if p and p["id"] > getattr(self, "seen", {}).get("id", 0):
                        self.seen = p
                        agent_scripts.write_run_reply(self.runs, 5, "envres.%d" % p["id"], answer)
                        return
                    time.sleep(0.05)
            t = threading.Thread(target=tinyops)
            t.start()
        r = subprocess.run(["sh", str(self.sh), *a], cwd=str(self.d), env=self.env, capture_output=True, text=True, timeout=30)
        if answer:
            t.join()
        return r

    def test_ok(self):
        self.write(uni(path=str(self.udir)))
        r = self.run_("starten", "Integrationstests", "gegen", "die", "DB", answer="ok\nUmsysteme laufen.")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Umsysteme laufen.", r.stdout)
        self.assertEqual(self.seen, {"id": 1, "action": "starten", "universe": "t-1-a", "reason": "Integrationstests gegen die DB"})
        self.assertIn("Bitte 1", r.stderr)

    def test_rejected_and_numbering(self):
        self.write(uni(path=str(self.udir)))
        r = self.run_("starten", answer="abgelehnt\nSchon 3 Starts.")
        self.assertEqual(r.returncode, 1)
        self.assertIn("Schon 3 Starts.", r.stdout)
        r = self.run_("starten", "-u", "t-1-a", answer="fehler\nnein")
        self.assertEqual(r.returncode, 1)
        self.assertEqual(self.seen["id"], 2, "jede Bitte eine neue Nummer")

    def test_timeout_and_wait(self):
        self.write(uni(path=str(self.udir)))
        r = self.run_("starten", "-t", "2")
        self.assertEqual(r.returncode, 3)
        self.assertIn("tinyops-env starten --wait 1", r.stderr)
        r = self.run_("starten", "-t", "2")
        self.assertEqual(r.returncode, 3, "keine zweite Bitte, solange die erste offen ist")
        self.assertIn("Bitte 1 ist noch offen", r.stderr)
        self.assertEqual(unienv.parse_request(agent_scripts.read_run_file(self.runs, 5, unienv.REQ))["id"], 1)
        agent_scripts.write_run_reply(self.runs, 5, "envres.1", "ok\nläuft")
        r = self.run_("starten", "--wait", "1")
        self.assertEqual(r.returncode, 0)
        self.assertIn("läuft", r.stdout)

    def test_write_error_keeps_number(self):
        """Review vom 27.12.: Lässt sich die Bitte nicht schreiben, bleibt die Nummer, wie sie war; danach geht eine neue Bitte."""
        self.write(uni(path=str(self.udir)))
        (self.runs / "5.envreq.tmp").mkdir()              # blockiert das Schreiben der Bitte
        r = self.run_("starten", "-t", "2")
        self.assertEqual(r.returncode, 1)
        self.assertIn("nichts gestartet", r.stderr)
        self.assertEqual((self.runs / "5.envn").read_text().strip(), "0")
        (self.runs / "5.envreq.tmp").rmdir()
        r = self.run_("starten", answer="ok\nläuft")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.seen["id"], 1)

    def test_elsewhere_or_nothing(self):
        self.write(uni(path=str(self.d / "fehlt")))
        r = self.run_("starten")
        self.assertEqual(r.returncode, 5)
        self.assertIn("nur für Agenten auf dem Rechner von tinyops", r.stderr)
        self.assertFalse((self.runs / "5.envreq").exists())
        self.write(uni(path=str(self.udir), compose=False))
        self.assertEqual(self.run_("starten").returncode, 2)
        (self.runs / "5.universe").unlink()
        r = self.run_("starten")
        self.assertEqual(r.returncode, 2)
        self.assertIn("kein Universum", r.stderr)
        self.assertFalse((self.runs / "5.envreq").exists())

    def test_bad_input(self):
        self.write(uni(path=str(self.udir)))
        for args in (("starten", "-u", "../x"), ("starten", "-u", "t-1-b"), ("starten", "-u"), ("starten", "--force"),
                     ("starten", "--wait", "x"), ("starten", "-u", "t-1-a\nx")):
            self.assertEqual(self.run_(*args).returncode, 2, args)
        self.assertFalse((self.runs / "5.envreq").exists())

    def test_long_reason_still_readable(self):
        """Ein sehr langer Grund wird gekürzt, damit tinyops die Bitte noch lesen kann (sonst wartete der Agent vergeblich)."""
        self.write(uni(path=str(self.udir)))
        r = self.run_("starten", "x" * 9000, answer="ok\nläuft")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(len(self.seen["reason"]), 300)
        r = self.run_("starten", '"\\' * 3000, answer="ok\nläuft")      # Anführungszeichen und Backslashes: gekürzt vor dem Escapen
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.seen["id"], 2)
        self.assertTrue(set(self.seen["reason"]) <= {'"', "\\"})

    def test_quotes_in_reason(self):
        self.write(uni(path=str(self.udir)))
        self.run_("starten", 'a "b" \\ $(id)', answer="ok\nx")
        self.assertEqual(self.seen["reason"], 'a "b" \\ $(id)', "der Grund ist Text, nichts wird ausgeführt")


class InApp(unittest.TestCase):
    def setUp(self):
        base = Path(tempfile.mkdtemp())
        c = server.load_config(None)
        c.update(data_dir=str(base / "data"), connections=[{"id": "box", "name": "box", "host": "box.example"}],
                 agents=[{"id": "dev", "name": "Dev", "kind": "custom", "connection": "local", "workspace_root": str(base), "cloud": False,
                          "command": "true {prompt_file}", "isolation": "shared"},
                         {"id": "far", "name": "Far", "kind": "custom", "connection": "box", "workspace_root": "/w", "cloud": False,
                          "command": "true {prompt_file}", "isolation": "shared"}],
                 projects=[{"id": 7, "name": "repo"}])
        (base / "repo").mkdir()
        self.app = server.App(c, False, {}, base / "config.json", watchdog=False)
        self.svc, self.st = self.app.agents, self.app.store
        self.svc.run_dir = Path(tempfile.mkdtemp())       # eigener Ordner: Laufnummern beginnen je Datenbank bei 1
        u = uni()
        self.st.uni_set(u["name"], {k: v for k, v in u.items() if k not in ("name", "created")})
        self.st.uni_set("t-2", {k: v for k, v in uni("t-2", key="T-2").items() if k not in ("name", "created")})
        self.calls = []

        def compose(u, action, actor="du", **det):
            self.calls.append((u["name"], action, actor, det))
            self.app._uni_jobs()[u["name"]] = {"state": "startet"}
            return {"ok": True}
        self.app._uni_compose = compose

    def run_for(self, agent="dev", ticket="T-1"):
        rid = self.svc.assign(agent, ticket, 7, "", "Titel")
        self.st.agent_run_update(rid, status="läuft", started=time.time())
        return rid

    def ask(self, rid, k=1, name=""):
        (self.svc.run_dir / ("%d.envreq" % rid)).write_text(json.dumps({"id": k, "action": "starten", "universe": name, "reason": "Tests"}))

    def reply(self, rid, k=1):
        f = self.svc.run_dir / ("%d.envres.%d" % (rid, k))
        return f.read_text() if f.exists() else None

    def test_wired_in_watchdog(self):
        self.assertIn("self.universe_request_tick()", inspect.getsource(server.App._watchdog))

    def test_start_and_answer(self):
        rid = self.run_for()
        self.ask(rid)
        self.assertEqual(self.app.universe_request_tick(), [])
        self.assertEqual(self.calls, [("t-1-a", "up", "agent", {"run": rid, "reason": "Tests"})])
        self.assertIsNone(self.reply(rid))
        self.assertEqual(self.app.universe_request_tick(), [], "fährt noch")
        self.assertEqual(len(self.calls), 1, "kein zweiter Start für dieselbe Bitte")
        self.app._uni_jobs()["t-1-a"] = {"state": "läuft"}
        out = self.app.universe_request_tick()
        self.assertEqual([x[:2] for x in out], [(rid, 1)])
        self.assertTrue(self.reply(rid).startswith("ok\n"))
        self.assertEqual(self.app.universe_request_tick(), [])
        self.assertEqual(json.loads(self.st.kv_get(unienv.KV))[str(rid)], {"done": 1, "starts": 1})

    def test_only_own_task(self):
        rid = self.run_for()
        self.ask(rid, name="t-2")
        self.app.universe_request_tick()
        self.assertEqual(self.calls, [], "das Universum einer anderen Aufgabe nie")
        self.assertTrue(self.reply(rid).startswith("abgelehnt\n"))

    def test_remote_run_rejected(self):
        rid = self.run_for("far")
        self.ask(rid)                     # läge eine solche Datei hier, gilt sie nicht: der Lauf ist auf einem Agenten-Rechner
        self.app.universe_request_tick()
        self.assertEqual(self.calls, [])
        self.assertTrue(self.reply(rid).startswith("abgelehnt\n"))

    def test_reservation_before_docker(self):
        """Review vom 27.12.: Start und «pending» stehen in kv, bevor docker aufgerufen wird. Schlägt das Speichern fehl, startet nichts;
        geht danach etwas schief, startet dieselbe Bitte nie ein zweites Mal."""
        rid = self.run_for()
        self.ask(rid)
        seen = []
        orig = self.app._uni_compose

        def compose(u, action, actor="du", **det):
            seen.append(json.loads(self.st.kv_get(unienv.KV))[str(rid)])
            return orig(u, action, actor, **det)
        self.app._uni_compose = compose
        kv_set = self.st.kv_set
        self.st.kv_set = lambda k, v: 1 / 0
        self.assertEqual(self.app.universe_request_tick(), [])
        self.assertEqual(self.calls, [], "ohne gespeicherte Reservierung kein Start")
        self.st.kv_set = kv_set
        self.app.universe_request_tick()
        self.assertEqual(seen, [{"done": 0, "starts": 1, "pending": {"id": 1, "name": "t-1-a", "since": seen[0]["pending"]["since"]}}])
        calls = {"n": 0}

        def flaky(k, v):                 # das Speichern am Ende des Ticks schlägt einmal fehl
            calls["n"] += 1
            if calls["n"] == 1:
                raise OSError("voll")
            kv_set(k, v)
        self.st.kv_set = flaky
        self.app._uni_jobs()["t-1-a"] = {"state": "fehler"}
        self.app.universe_request_tick()
        self.st.kv_set = kv_set
        for _ in range(5):
            self.app._uni_jobs()["t-1-a"] = {"state": "fehler"}
            self.app.universe_request_tick()
        self.assertEqual(len(self.calls), 1, "dieselbe Bitte startet nie zweimal")
        self.assertTrue(self.reply(rid).startswith("fehler\n"))

    def test_start_failed_and_reply_not_written(self):
        """Lässt sich der Start nicht auslösen und die Antwort nicht schreiben, gilt die Bitte als nicht bearbeitet (nächster Tick)."""
        def busy(u, action, actor="du", **det):
            raise UserError("Läuft schon. Kurz warten.")
        self.app._uni_compose = busy
        rid = self.run_for()
        self.ask(rid)
        import agent_scripts as ascr
        orig = ascr.write_run_reply
        ascr.write_run_reply = lambda *a: False
        try:
            self.app.universe_request_tick()
        finally:
            ascr.write_run_reply = orig
        self.assertIn("unsent", json.loads(self.st.kv_get(unienv.KV))[str(rid)], "die Antwort bleibt festgehalten")
        self.app.universe_request_tick()
        self.assertTrue(self.reply(rid).startswith("fehler\n"))
        self.assertEqual(json.loads(self.st.kv_get(unienv.KV))[str(rid)], {"done": 1, "starts": 0})

    def test_crash_before_reply(self):
        """Review vom 27.12. (3. Runde): tinyops endet zwischen dem Festhalten und dem Schreiben der Antwort → nach dem Neustart
        kommt die Antwort trotzdem, ohne einen Start."""
        def busy(u, action, actor="du", **det):
            raise UserError("Läuft schon. Kurz warten.")
        self.app._uni_compose = busy
        rid = self.run_for()
        self.ask(rid)
        import agent_scripts as ascr
        orig = ascr.write_run_reply

        def crash(*a):
            raise SystemExit("tinyops beendet")
        ascr.write_run_reply = crash
        try:
            with self.assertRaises(SystemExit):
                self.app._uni_requests()
        finally:
            ascr.write_run_reply = orig
        self.assertIsNone(self.reply(rid))
        self.app._uni_compose = lambda *a, **k: self.fail("kein Start beim Nachliefern")
        self.app.universe_request_tick()
        self.assertTrue(self.reply(rid).startswith("fehler\n"))
        self.assertIn("Läuft schon", self.reply(rid))

    def test_finished_runs_and_no_request(self):
        rid = self.run_for()
        self.assertEqual(self.app.universe_request_tick(), [])
        self.assertIsNone(self.st.kv_get(unienv.KV), "ohne Bitte schreibt der Wächter nichts")
        self.ask(rid)
        self.app.universe_request_tick()
        self.st.agent_run_update(rid, status="fertig")
        self.app.universe_request_tick()
        self.assertEqual(json.loads(self.st.kv_get(unienv.KV)), {}, "Stand fertiger Läufe wird vergessen")

    def test_start_raises(self):
        def busy(u, action, actor="du", **det):
            raise UserError("Läuft schon. Kurz warten.")
        self.app._uni_compose = busy
        rid = self.run_for()
        self.ask(rid)
        self.app.universe_request_tick()
        self.assertTrue(self.reply(rid).startswith("fehler\n"))
        self.assertIn("Läuft schon", self.reply(rid))
        self.assertEqual(json.loads(self.st.kv_get(unienv.KV))[str(rid)], {"done": 1, "starts": 0})

    def test_errors_do_not_stop_watchdog(self):
        self.st.agent_runs = lambda **k: 1 / 0
        self.assertEqual(self.app.universe_request_tick(), [])

    def test_demo_does_nothing(self):
        self.app.demo = True
        rid = self.run_for()
        self.ask(rid)
        self.assertEqual(self.app.universe_request_tick(), [])
        self.assertEqual(self.calls, [])

    def test_audit_actor(self):
        """«Starten» aus dem Lauf steht im Audit mit actor=agent und Nummer des Laufs."""
        seen = []
        self.app.audit = lambda action, target="", ok=True, actor="du", **d: seen.append((action, actor, d))
        u = dict(uni(), path=tempfile.mkdtemp())
        orig = server.App._uni_compose
        import area_universe
        old = area_universe.subprocess.run
        area_universe.subprocess.run = lambda *a, **k: subprocess.CompletedProcess(a, 0, "", "")
        try:
            orig(self.app, u, "up", actor="agent", run=9, reason="Tests")
            for _ in range(100):
                if seen:
                    break
                time.sleep(0.02)
        finally:
            area_universe.subprocess.run = old
        self.assertEqual(seen[0][:2], ("universe.up", "agent"))
        self.assertEqual(seen[0][2]["run"], 9)

    def test_tool_in_prompt(self):
        tools = (ROOT / "prompts" / "agent-tools.md").read_text(encoding="utf-8")
        self.assertIn("tinyops-env starten", tools)


if __name__ == "__main__":
    unittest.main()
