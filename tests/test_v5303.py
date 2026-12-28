"""2026.53.3, Endspurt A (siebter Teil): `tinyops-env anlegen`. Ein Agent auf dem Rechner von tinyops bittet, das Universum seiner
Aufgabe anzulegen; tinyops legt es an wie «Anlegen» unter Universen (Vorlage, sein Lauf als Quelle) und antwortet (E27). Nur lokale
Läufe, nur solange die Aufgabe kein Universum hat, höchstens einmal je Lauf; das Ergebnis wird gegen den Store geprüft."""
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
import unicreate  # noqa: E402
import unienv  # noqa: E402

VARS = [{"id": "standard", "name": "Standard", "template": "/w/agg"}, {"id": "voll", "name": "Alles", "template": "/w/agg"}]


def uni(name="t-1", key="T-1", **kw):
    d = {"name": name, "key": key, "title": "T-1 · Standard", "path": "/w/u-" + name, "compose": True, "up": False, "created": 5}
    d.update(kw)
    return d


def req(k=1, variant="", reason="Integrationstests"):
    return {"id": k, "action": "anlegen", "universe": "", "variant": variant, "reason": reason}


def ctx(variants=VARS[:1], have=(), ticket="T-1", most=3):
    return {"ticket": ticket, "variants": list(variants), "have": list(have), "max": most}


class Rules(unittest.TestCase):
    def test_parse(self):
        p = unienv.parse_request(json.dumps({"id": 3, "action": "anlegen", "universe": "", "variant": "voll", "reason": "x", "ts": 1}))
        self.assertEqual(p, {"id": 3, "action": "anlegen", "universe": "", "variant": "voll", "reason": "x"})
        self.assertEqual(unienv.parse_request('{"id": 1, "action": "anlegen"}')["variant"], "")
        self.assertNotIn("variant", unienv.parse_request('{"id": 1, "action": "starten", "variant": "voll"}'))
        for bad in ('{"id": 1, "action": "anlegen", "variant": "-x"}', '{"id": 1, "action": "anlegen", "variant": "A B"}',
                    '{"id": 1, "action": "anlegen", "variant": "x\\ny"}', '{"id": 1, "action": "bearbeiten"}'):
            self.assertIsNone(unienv.parse_request(bad), bad)

    def test_name_for(self):
        self.assertEqual(unicreate.name_for("ABC-123", []), "abc-123")
        self.assertEqual(unicreate.name_for("ABC-123", ["abc-123"]), "abc-123-2")
        self.assertEqual(unicreate.name_for("X", []), "u-x", "Universen brauchen zwei Zeichen")
        self.assertEqual(unicreate.name_for("", []), "")
        self.assertEqual(unicreate.name_for("A-1", ["a-1"] + ["a-1-%d" % i for i in range(2, 6)]), "")
        self.assertTrue(unienv.name_ok(unicreate.name_for("SEHR-LANGER-TICKET-SCHLUESSEL-12345", [])))

    def test_variant(self):
        self.assertEqual(unicreate.pick_variant(VARS[:1], "")[0]["id"], "standard", "die einzige ohne -v")
        v, why = unicreate.pick_variant(VARS, "")
        self.assertIsNone(v)
        self.assertIn("standard (Standard)", why)
        self.assertEqual(unicreate.pick_variant(VARS, "voll")[0]["id"], "voll")
        self.assertIn("gibt es nicht", unicreate.pick_variant(VARS, "weg")[1])
        self.assertIn("keine Vorlage", unicreate.pick_variant([], "")[1])
        self.assertIn("keine Vorlage", unicreate.pick_variant([{"id": "x", "name": "ohne"}], "")[1], "ohne Aggregator zählt nicht")

    def test_accept_then_ok(self):
        e, rep, todo = unienv.handle(req(1), None, [], {}, ctx(), now=100, local=True)
        self.assertIsNone(rep)
        self.assertEqual(todo, ("anlegen", {"name": "t-1", "variant": "standard"}))
        self.assertEqual(e, {"done": 0, "starts": 0, "creates": 1, "pending": {"id": 1, "action": "anlegen", "name": "t-1", "since": 100}})
        jobs = {"t-1": {"state": unicreate.JOB, "key": "T-1"}}
        e2, rep, todo = unienv.handle(req(1), e, [], jobs, ctx(), now=200, local=True)
        self.assertEqual((rep, todo), (None, None), "legt noch an: warten, kein zweiter Auftrag")
        e3, rep, todo = unienv.handle(req(1), e2, [uni()], {}, ctx(), now=300, local=True)
        self.assertTrue(rep[1].startswith("ok\n"), rep)
        self.assertEqual(todo, ("zeigen", None), "erst $R/<nr>.universe neu, dann die Antwort")
        self.assertEqual(e3, {"done": 1, "starts": 0, "creates": 1})
        self.assertEqual(unienv.handle(req(1), e3, [uni()], {}, ctx(), now=310, local=True)[1:], (None, None), "dieselbe Bitte nur einmal")

    def test_failed_safe_or_unclear(self):
        e = unienv.handle(req(1), None, [], {}, ctx(), now=0, local=True)[0]
        _, rep, _ = unienv.handle(None, e, [], {"t-1": {"state": "fehler", "why": "Branch fehlt", "clean": True}}, ctx(), now=10)
        self.assertTrue(rep[1].startswith("fehler\n"))
        self.assertIn("Branch fehlt", rep[1])
        _, rep, _ = unienv.handle(None, e, [], {}, ctx(), now=10)
        self.assertTrue(rep[1].startswith("unklar\n"), "Auftrag weg, kein Universum: nicht raten")
        _, rep, _ = unienv.handle(None, e, [], {"t-1": {"state": unicreate.JOB}}, ctx(), now=unicreate.WAIT_MAX + 1)
        self.assertTrue(rep[1].startswith("unklar\n"), "nach WAIT_MAX unklar, nicht fehlgeschlagen")

    def test_rejections(self):
        def no(r, entry=None, mine=(), jobs=None, c=None, local=True):
            e, rep, todo = unienv.handle(r, entry, list(mine), jobs or {}, c or ctx(), now=1, local=local)
            self.assertIsNone(todo)
            self.assertTrue(rep[1].startswith("abgelehnt\n"), rep)
            self.assertEqual(e["done"], r["id"])
            self.assertNotIn("pending", e)
            return rep[1]
        self.assertIn("Rechner von tinyops", no(req(1), local=False))
        self.assertIn("schon das Universum t-1", no(req(1), mine=[uni()]))
        self.assertIn("schon ein Universum angelegt", no(req(2), entry={"done": 1, "creates": 1}))
        self.assertIn("Schon 3 Universen", no(req(1), c=ctx(have=["a", "b", "c"])))
        self.assertIn("Schon 3 Universen", no(req(1), c=ctx(have=["a", "b"]), jobs={"c": {"state": unicreate.JOB, "key": "T-9"}}),
                      "was gerade angelegt wird, zählt mit")
        self.assertIn("gerade angelegt", no(req(1), jobs={"t-1": {"state": unicreate.JOB, "key": "T-1"}}), "ein zweiter Lauf derselben Aufgabe")
        self.assertIn("nenne eine mit -v", no(req(1), c=ctx(variants=VARS)))
        self.assertIn("keine Vorlage", no(req(1), c=ctx(variants=[])))

    def test_counters_survive_starts(self):
        e = {"done": 1, "starts": 0, "creates": 1}
        e2, rep, todo = unienv.handle({"id": 2, "action": "starten", "universe": "", "reason": ""}, e, [uni()], {}, ctx(), now=1, local=True)
        self.assertEqual(todo, ("starten", "t-1"))
        self.assertEqual(e2["creates"], 1, "ein Start setzt das Anlegen nicht zurück")
        self.assertEqual(unienv.start_failed(e2, "x")[0]["creates"], 1)

    def test_start_pending_first(self):
        """Wartet ein Start noch, bleibt eine neue Bitte «anlegen» liegen, bis er beantwortet ist (eine Bitte nach der anderen)."""
        e = {"done": 0, "starts": 1, "pending": {"id": 1, "name": "t-1", "since": 0}}
        e2, rep, todo = unienv.handle(req(2), e, [uni()], {"t-1": {"state": "startet"}}, ctx(), now=5, local=True)
        self.assertEqual((rep, todo), (None, None))
        self.assertEqual(e2["pending"]["id"], 1)

    def test_body(self):
        prep = {"template": {"path": "/w/agg"}, "repos": [{"name": "backend", "pick": {"kind": "run"}}, {"name": "web", "pick": {"kind": "release"}},
                                                          {"name": "kaputt"}]}
        b = unicreate.body(prep, {"name": "t-1", "variant": "standard"}, "T-1", 12)
        self.assertEqual(b, {"name": "t-1", "key": "T-1", "template": "/w/agg", "variant": "standard", "open": False,
                             "repos": {"backend": {"kind": "run"}, "web": {"kind": "release"}}, "source": {"kind": "run", "run": 12}})
        for bad in ({"error": "kein Aggregator"}, {"template": None}, None):
            with self.assertRaises(ValueError):
                unicreate.body(bad, {"name": "t-1", "variant": "x"}, "T-1", 1)

    def test_work_with_fake_ports(self):
        jobs, seen, made = {}, [], []
        ports = unicreate.Ports(prepare=lambda key, v, src: (seen.append((key, v, src)) or {"template": {"path": "/w/agg"}, "repos": []}),
                                create=made.append, jobs=jobs, audit=lambda a, t, **d: seen.append((a, t, d)))
        plan = {"name": "t-1", "variant": "standard"}
        unicreate.mark(jobs, plan, "T-1", now=1)
        self.assertEqual(jobs["t-1"]["state"], unicreate.JOB)
        self.assertTrue(unicreate.work(plan, "T-1", 12, "Tests", ports))
        self.assertEqual(seen[0], ("T-1", "standard", {"kind": "run", "run": 12}))
        self.assertEqual(made[0]["source"], {"kind": "run", "run": 12})
        self.assertFalse(made[0]["open"], "IntelliJ öffnet nicht für einen Agenten")
        self.assertNotIn("t-1", jobs)
        self.assertEqual(seen[1][:2], ("universe.create_request", "T-1"))
        self.assertEqual((seen[1][2]["actor"], seen[1][2]["run"], seen[1][2]["ok"]), ("agent", 12, True))

        def boom(b):
            raise RuntimeError("Branch weg token=geheim")
        ports.create = boom
        ports.scrub = lambda s: s.replace("geheim", "***")
        self.assertFalse(unicreate.work(plan, "T-1", 12, "", ports))
        self.assertEqual(jobs["t-1"]["state"], "fehler")
        self.assertNotIn("geheim", jobs["t-1"]["why"])


class ReviewFirst(unittest.TestCase):
    """Review vom 28.12. (1. Runde): sicherer Fehlschlag nur mit bestätigter Rücknahme; der laufende Lauf als Quelle."""
    def test_unclean_failure_is_unclear(self):
        e = unienv.handle(req(1), None, [], {}, ctx(), now=0, local=True)[0]
        e2, rep, _ = unienv.handle(None, e, [], {"t-1": {"state": "fehler", "why": "Schreibfehler", "clean": False}}, ctx(), now=5)
        self.assertTrue(rep[1].startswith("unklar\n"), rep)
        self.assertEqual(e2["creates"], 1, "unklar zählt: nicht nochmals anlegen")
        e3, rep, _ = unienv.handle(None, e, [], {"t-1": {"state": "fehler", "why": "Branch fehlt", "clean": True}}, ctx(), now=5)
        self.assertTrue(rep[1].startswith("fehler\n"))
        self.assertNotIn("creates", e3, "sicher nichts angelegt: zählt nicht, ein neuer Versuch geht")
        self.assertEqual(unienv.handle(req(2), e3, [], {}, ctx(), now=6, local=True)[2][0], "anlegen")

    def test_work_reports_rollback(self):
        jobs, plan = {}, {"name": "t-1", "variant": "standard"}
        prep = lambda *a: {"template": {"path": "/w/agg"}, "repos": []}         # noqa: E731

        def fail(clean):
            def create(b):
                err = RuntimeError("kaputt")
                if clean is not None:
                    err.undo_ok = clean
                raise err
            return create
        for clean, want in ((True, True), (False, False), (None, False)):
            unicreate.work(plan, "T-1", 1, "", unicreate.Ports(prepare=prep, create=fail(clean), jobs=jobs, audit=lambda *a, **k: None))
            self.assertIs(jobs["t-1"]["clean"], want, clean)

        def bad_prep(*a):
            raise RuntimeError("kein Aggregator")
        unicreate.work(plan, "T-1", 1, "", unicreate.Ports(prepare=bad_prep, create=fail(None), jobs=jobs, audit=lambda *a, **k: None))
        self.assertIs(jobs["t-1"]["clean"], True, "vor dem Anlegen ist sicher nichts entstanden")

    def test_progress_rollback(self):
        import unibuild
        d = Path(tempfile.mkdtemp())
        p = unibuild.Progress()
        p.undo += [lambda: (0, "", ""), lambda: True]
        self.assertTrue(p.rollback())
        p.undo.append(lambda: (128, "", "fatal"))
        self.assertFalse(p.rollback(), "Exit-Code ungleich 0 ist keine bestätigte Rücknahme")

        def boom():
            raise OSError("nein")
        p = unibuild.Progress()
        p.undo.append(boom)
        self.assertFalse(p.rollback())
        p = unibuild.Progress()
        p.folder = d / "u-x"
        p.folder.mkdir()
        (p.folder / "pom.xml").write_text("halb")
        self.assertFalse(p.rollback(), "halb geschriebener Ordner ohne Markierung bleibt stehen")


class Helper(unittest.TestCase):
    """Das Skript, mit tinyops als Ersatz (ein Thread, der die Antwort schreibt)."""
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        self.runs = self.d / "runs"
        self.runs.mkdir()
        self.sh = self.d / "tinyops-env"
        self.sh.write_text(agent_scripts.HELPERS["tinyops-env"], encoding="utf-8")
        (self.runs / "5.envlocal").write_text("1\n")
        self.env = dict(os.environ, TINYOPS_RUN_DIR=str(self.runs), TINYOPS_RUN_ID="5", LC_ALL="C.UTF-8")

    def run_(self, *a, answer=None):
        t = None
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
        if t:
            t.join()
        return r

    def test_ok(self):
        r = self.run_("anlegen", "-v", "voll", "Integrationstests", "brauchen", "die", "DB", answer="ok\nUniversum t-1 angelegt.")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Universum t-1 angelegt.", r.stdout)
        self.assertEqual(self.seen, {"id": 1, "action": "anlegen", "universe": "", "variant": "voll", "reason": "Integrationstests brauchen die DB"})

    def test_exit_codes_and_shared_numbers(self):
        r = self.run_("anlegen", answer="abgelehnt\nnein")
        self.assertEqual(r.returncode, 1)
        r = self.run_("anlegen", answer="unklar\nNicht nochmals anlegen.")
        self.assertEqual(r.returncode, 4, "unklar ist kein Fehlschlag: nicht nochmals anlegen")
        self.assertEqual(self.seen["id"], 2)
        (self.runs / "5.universe").write_text(unienv.text([uni(path=str(self.d))], "T-1"), encoding="utf-8")
        (self.d / "compose.yaml").write_text("services: {}\n")
        r = self.run_("starten", answer="ok\nläuft")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.seen, {"id": 3, "action": "starten", "universe": "t-1", "reason": ""}, "eine Nummernfolge für beide")

    def test_wait(self):
        self.env["TINYOPS_ENV_TIMEOUT"] = "2"
        r = self.run_("anlegen")
        self.assertEqual(r.returncode, 3)
        self.assertIn("tinyops-env anlegen --wait 1", r.stderr)
        r = self.run_("anlegen")
        self.assertEqual(r.returncode, 3, "eine offene Bitte zuerst")
        self.assertIn("Bitte 1 ist noch offen", r.stderr)
        agent_scripts.write_run_reply(self.runs, 5, "envres.1", "ok\nangelegt")
        r = self.run_("anlegen", "--wait", "1")
        self.assertEqual(r.returncode, 0)

    def test_not_here_or_bad(self):
        (self.runs / "5.envlocal").unlink()
        r = self.run_("anlegen")
        self.assertEqual(r.returncode, 5)
        self.assertFalse((self.runs / "5.envreq").exists(), "auf einem Agenten-Rechner keine Bitte, die nie jemand liest")
        (self.runs / "5.envlocal").write_text("1\n")
        for a in (["-v", "Gross"], ["-v", "-x"], ["-v"], ["--falsch"]):
            r = self.run_("anlegen", *a)
            self.assertEqual(r.returncode, 2, a)
        self.assertFalse((self.runs / "5.envreq").exists())

    def test_show_without_universe(self):
        r = self.run_("zeigen")
        self.assertIn("tinyops-env anlegen", r.stdout)


class InApp(unittest.TestCase):
    def setUp(self):
        base = Path(tempfile.mkdtemp())
        c = server.load_config(None)
        c.update(data_dir=str(base / "data"), connections=[{"id": "box", "name": "box", "host": "box.example"}],
                 agents=[{"id": "dev", "name": "Dev", "kind": "custom", "connection": "local", "workspace_root": str(base), "cloud": False,
                          "command": "true {prompt_file}", "isolation": "shared"},
                         {"id": "dev2", "name": "Dev 2", "kind": "custom", "connection": "local", "workspace_root": str(base), "cloud": False,
                          "command": "true {prompt_file}", "isolation": "shared"},
                         {"id": "far", "name": "Far", "kind": "custom", "connection": "box", "workspace_root": "/w", "cloud": False,
                          "command": "true {prompt_file}", "isolation": "shared"}],
                 projects=[{"id": 7, "name": "repo"}], universes={"variants": VARS[:1]})
        (base / "repo").mkdir()
        self.app = server.App(c, False, {}, base / "config.json", watchdog=False)
        self.svc, self.st = self.app.agents, self.app.store
        self.svc.run_dir = Path(tempfile.mkdtemp())
        self.made, self.gate = [], threading.Event()
        self.gate.set()

        def prepare(q):
            return {"key": q("key"), "template": {"path": "/w/agg"}, "repos": [{"name": "repo", "pick": {"kind": "run"}}],
                    "variant": q("variant"), "src": json.loads(q("src"))}

        def create(b, old=None, active=False):
            self.assertIsNone(old)
            self.assertTrue(active, "der anfragende Lauf läuft noch")
            self.gate.wait(10)
            if b.get("name") in ("boom", "halb"):
                err = RuntimeError("Worktree nicht angelegt")
                err.undo_ok = b["name"] == "boom"          # wie _uni_build: bestätigte Rücknahme oder nicht
                raise err
            self.made.append(b)
            self.st.uni_set(b["name"], {"path": "/w/u-" + b["name"], "key": b["key"], "title": "x", "compose": True, "up": False})
            return {}
        self.app.universe_prepare, self.app._uni_build = prepare, create

    def run_for(self, agent="dev", ticket="T-1"):
        rid = self.svc.assign(agent, ticket, 7, "", "Titel")
        self.st.agent_run_update(rid, status="läuft", started=time.time())
        return rid

    def ask(self, rid, k=1, variant=""):
        (self.svc.run_dir / ("%d.envreq" % rid)).write_text(json.dumps({"id": k, "action": "anlegen", "universe": "", "variant": variant, "reason": "Tests"}))

    def reply(self, rid, k=1):
        f = self.svc.run_dir / ("%d.envres.%d" % (rid, k))
        return f.read_text() if f.exists() else None

    def settle(self):
        for t in threading.enumerate():
            if t.name == "universe-create":
                t.join(10)

    def test_create_and_answer(self):
        rid = self.run_for()
        self.ask(rid)
        self.assertEqual(self.app.universe_request_tick(), [])
        self.assertEqual(json.loads(self.st.kv_get(unienv.KV))[str(rid)]["pending"]["action"], "anlegen", "erst festgehalten")
        self.settle()
        self.assertEqual(self.made[0]["source"], {"kind": "run", "run": rid})
        self.assertEqual((self.made[0]["key"], self.made[0]["name"], self.made[0]["variant"]), ("T-1", "t-1", "standard"))
        out = self.app.universe_request_tick()
        self.assertEqual([x[:2] for x in out], [(rid, 1)])
        self.assertTrue(self.reply(rid).startswith("ok\n"))
        shown = (self.svc.run_dir / ("%d.universe" % rid)).read_text()
        self.assertIn("Universum t-1", shown, "tinyops-env zeigt das neue Universum")
        self.assertEqual(self.app.universe_request_tick(), [])
        self.assertEqual(len(self.made), 1)

    def test_waits_while_creating(self):
        self.gate.clear()
        rid = self.run_for()
        self.ask(rid)
        self.app.universe_request_tick()
        self.assertEqual(self.app.universe_request_tick(), [], "legt noch an")
        rid2 = self.run_for("dev2")                # ein zweiter Lauf derselben Aufgabe
        self.ask(rid2)
        self.app.universe_request_tick()
        self.assertIn("gerade angelegt", self.reply(rid2))
        self.gate.set()
        self.settle()
        self.app.universe_request_tick()
        self.assertTrue(self.reply(rid).startswith("ok\n"))
        self.assertEqual(len(self.made), 1)

    def test_failure_is_reported(self):
        rid = self.run_for(ticket="BOOM")
        self.ask(rid)
        self.app.universe_request_tick()
        self.settle()
        self.app.universe_request_tick()
        self.assertTrue(self.reply(rid).startswith("fehler\n"))
        self.assertIn("Worktree nicht angelegt", self.reply(rid))
        rid = self.run_for(ticket="HALB")
        self.ask(rid)
        self.app.universe_request_tick()
        self.settle()
        self.app.universe_request_tick()
        self.assertTrue(self.reply(rid).startswith("unklar\n"), "Rücknahme nicht bestätigt: kein sicherer Fehlschlag")

    def test_restart_means_unclear(self):
        rid = self.run_for()
        self.st.kv_set(unienv.KV, json.dumps({str(rid): {"done": 0, "starts": 0, "creates": 1,
                                                          "pending": {"id": 1, "action": "anlegen", "name": "t-1", "since": time.time()}}}))
        self.app.universe_request_tick()
        self.assertTrue(self.reply(rid).startswith("unklar\n"))
        self.assertEqual(self.made, [], "nie ein zweites Mal blind anlegen")

    def test_remote_and_existing(self):
        rid = self.run_for("far")
        self.ask(rid)
        self.app.universe_request_tick()
        self.assertTrue(self.reply(rid).startswith("abgelehnt\n"))
        self.st.uni_set("t-2", {"path": "/w/u-t-2", "key": "T-2", "title": "x", "compose": True, "up": False})
        rid = self.run_for(ticket="T-2")
        self.ask(rid)
        self.app.universe_request_tick()
        self.assertIn("schon das Universum t-2", self.reply(rid))
        self.settle()
        self.assertEqual(self.made, [])

    def test_local_marker_in_run_files(self):
        rid = self.run_for()
        self.assertEqual(self.app.universe_run_files(self.st.agent_run(rid)).get(unienv.LOCAL), "1")
        rid = self.run_for("far")
        self.assertNotIn(unienv.LOCAL, self.app.universe_run_files(self.st.agent_run(rid)))

    def test_running_run_as_source(self):
        """Review vom 28.12.: der anfragende Lauf läuft noch; als Quelle muss er trotzdem gehen, sonst scheitert der Standardfall."""
        rid = self.run_for()
        with self.assertRaises(Exception) as cm:
            server.App.run_checkout(self.app, rid, launch=False)
        self.assertIn("wenn der Lauf beendet ist", str(cm.exception))
        try:
            server.App.run_checkout(self.app, rid, launch=False, active=True)
        except Exception as e:                      # noqa: BLE001  hier ohne echten Branch; nur die Sperre zählt
            self.assertNotIn("wenn der Lauf beendet ist", str(e))
        seen = []
        self.app.run_checkout = lambda run, launch=True, active=None: seen.append((run, launch, active)) or {"path": "/w/x"}
        self.app._uni_ports(None, True).run_checkout(rid)
        self.app._uni_ports(None).run_checkout(rid)
        self.assertEqual(seen, [(rid, False, True), (rid, False, None)], "nur das Anlegen aus dem Lauf erlaubt den laufenden Lauf")

    def test_build_marks_rollback(self):
        """_uni_build meldet am Fehler, ob die Rücknahme bestätigt vollständig ist."""
        import unibuild
        orig = unibuild.build

        def build(b, old, ports, progress):
            progress.undo.append(lambda: (1, "", "worktree remove fehlgeschlagen"))
            raise RuntimeError("Schreibfehler")
        unibuild.build = build
        try:
            with self.assertRaises(RuntimeError) as cm:
                server.App._uni_build(self.app, {"name": "x"}, None, active=True)
        finally:
            unibuild.build = orig
        self.assertIs(cm.exception.undo_ok, False)

    def test_build_safe_only_before_writes(self):
        """Review vom 28.12. (2. Runde): ab «quellen» kann etwas liegen geblieben sein (Checkout des Laufs, Worktree des Aggregators),
        auch wenn die Rücknahme nichts meldet. Sicher ist nur ein Fehler in der Auswahl."""
        import unibuild
        orig = unibuild.build
        for done, want in (([], True), (["auswahl"], False), (["auswahl", "quellen"], False)):
            def build(b, old, ports, progress, done=done):
                for s in done:
                    progress.did(s)
                raise RuntimeError("kaputt")
            unibuild.build = build
            try:
                with self.assertRaises(RuntimeError) as cm:
                    server.App._uni_build(self.app, {"name": "x"}, None, active=True)
            finally:
                unibuild.build = orig
            self.assertIs(cm.exception.undo_ok, want, done)

    def test_real_build_failure_after_run_checkout_is_unclear(self):
        """Mit echtem _uni_build: der Checkout des laufenden Laufs ist angelegt, danach scheitert die Planung → «unklar»."""
        import unibuild
        made = []

        def run_checkout(run, launch=True, active=False):
            made.append(run)
            return {"path": "/w/x-run%d" % run}
        self.app.run_checkout = run_checkout
        orig_plan = unibuild.universe.plan

        def plan(*a, **k):
            raise RuntimeError("docker compose config: kaputt")
        tpl = Path(tempfile.mkdtemp()) / "agg"
        (tpl / ".run").mkdir(parents=True)
        (tpl / ".run" / "App.run.xml").write_text('<component name="ProjectRunConfigurationManager"><configuration name="App" type="Application"/></component>')
        (tpl / "pom.xml").write_text("<project><modules><module>../repo</module></modules></project>")
        unibuild.universe.plan = plan
        try:
            with self.assertRaises(Exception) as cm:
                server.App._uni_build(self.app, {"name": "t-9", "key": "T-9", "template": str(tpl), "repos": {"repo": {"kind": "run"}},
                                                 "source": {"kind": "run", "run": 1}, "open": False}, None, active=True)
        finally:
            unibuild.universe.plan = orig_plan
        self.assertTrue(made, "der Checkout des Laufs war schon angelegt")
        self.assertIs(cm.exception.undo_ok, False)

    def test_tool_in_prompt(self):
        self.assertIn("tinyops-env anlegen", (ROOT / "prompts" / "agent-tools.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
