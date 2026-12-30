"""2026.53.11 (Wunsch vom 30.12.): Gespräche zwischen Agenten (talk.py) und der Bericht über alles, was nicht lief (friction.py)."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("TINYOPS_HOME", tempfile.mkdtemp())
import ablauf  # noqa: E402
import agent_scripts  # noqa: E402
import friction  # noqa: E402
import relay  # noqa: E402
import server  # noqa: E402
import talk  # noqa: E402
from common import UserError  # noqa: E402

ROLES = {"plan": ["p"], "develop": ["d"], "review": ["r"], "test": ["t"]}


def S(to, text, **kw):
    return dict({"to": to, "text": text, "ts": 1, "sent": []}, **kw)


class Store:
    """Läufe im Speicher, wie agent_runs."""
    def __init__(self, *runs):
        self.r, self.d = {}, {}
        for i, (phase, says) in enumerate(runs, 1):
            self.add(phase, says)

    def add(self, phase, says=(), ask="", **kw):
        i = len(self.r) + 1
        self.r[i] = dict({"id": i, "ticket": "T", "agent": phase[0], "phase": phase, "status": "fertig", "ask": ask, "says": json.dumps(list(says)), "created": 100 + i, "summary": "", "reply": "", "mr": None}, **kw)
        return self.r[i]

    def agent_run(self, i): return dict(self.r[int(i)]) if int(i) in self.r else None
    def agent_runs(self, ticket=None, limit=0): return [dict(x) for x in reversed(list(self.r.values()))]
    def agent_run_update(self, i, **kw): self.r[i].update(kw)
    def kv_get(self, k): return self.d.get(k)
    def kv_set(self, k, v): self.d[k] = v

    def state(self, tid):
        return next(t for t in talk.threads(self.agent_runs()) if t["id"] == tid)["state"]


class Rules(unittest.TestCase):
    def setUp(self):
        self.log = []
        self.st = Store(("develop", []), ("review", [S("develop", "Soll 503 auch wiederholt werden?", kind="frage")]))

    def send(self, rid, text):
        old = self.st.r[rid]
        return self.st.add(old["phase"], ask=text, status="läuft", resume_of=str(rid))

    def step(self, **kw):
        return talk.next_step(self.st.agent_runs(), ROLES, **kw)

    def deliver(self, s):
        return talk.deliver(self.st, "T", s, self.send, lambda a: "Agent " + a, lambda *a, **k: self.log.append((a, k)))

    def answer(self, rid, *says):
        self.st.r[rid].update(status="fertig", says=json.dumps(list(says)))

    def test_question_answer_and_back(self):
        s = self.step()
        self.assertEqual((s["do"], s["run"], s["ids"], s["back"]), ("talk", 1, ["2.0"], False))
        n = self.deliver(s)
        self.assertEqual(self.st.state("2.0"), "unterwegs")
        ask = self.st.r[n]["ask"]
        self.assertTrue(talk.only_talk(ask))
        self.assertIn("### Nr. 2.0 · Frage von Agent r (Reviewer, Lauf 2)", ask)
        self.assertIn("tinyops-say --antwort NR", ask)
        got = talk.parse(ask)
        self.assertEqual((got[0]["id"], got[0]["kind"], got[0]["role"], got[0]["text"]), ("2.0", "Frage", "review", "Soll 503 auch wiederholt werden?"))
        self.answer(n, S("all", "Ja, siehe Retry.java:40", re="2.0"))
        self.assertEqual(self.st.state("2.0"), "antwort")
        s = self.step()
        self.assertEqual((s["run"], s["back"]), (2, True), "die Antwort geht in die Sitzung des Fragers")
        n = self.deliver(s)
        self.assertTrue(self.st.r[n]["ask"].startswith(talk.HEAD_BACK))
        self.assertFalse(talk.only_talk(self.st.r[n]["ask"]), "damit arbeitet er weiter: das ist ein Schritt")
        self.answer(n)
        self.assertEqual(self.st.state("2.0"), "geklärt")
        self.assertIsNone(self.step())
        self.assertIn("→ Ja, siehe Retry.java:40", talk.inbox(self.st.agent_runs(), "test"))
        self.assertEqual([x[1]["do"] for x in self.log], ["deliver"] * 2)

    def test_agreeing_answers_a_question_too(self):
        n = self.deliver(self.step())
        self.answer(n, S("all", "ja, genau so", re="2.0", end=True))
        s = self.step()
        self.assertEqual((s["do"], s["run"], s["back"]), ("talk", 2, True))
        self.answer(self.deliver(s))
        self.assertEqual(self.st.state("2.0"), "einig")
        self.assertIsNone(self.step())

    def test_bundled_per_recipient(self):
        self.st.add("test", [S("develop", "Port?", kind="frage")])
        self.assertEqual(self.step()["ids"], ["2.0", "3.0"])
        self.deliver(self.step())
        self.assertEqual(len(talk.parse(self.st.r[4]["ask"])), 2)

    def test_objection_agreed_or_split(self):
        self.st.r[2]["says"] = json.dumps([S("develop", "Schritt 3 bricht AK2", kind="einwand")])
        n = self.deliver(self.step())
        self.answer(n, S("all", "stimmt", re="2.0", end=True))
        self.assertEqual(self.st.state("2.0"), "einig")
        # sonst geht es hin und her, nach vier Beiträgen entscheidest du
        self.answer(n, S("all", "nein, weil", re="2.0"))
        for i in range(2):
            last = "%d.0" % n
            n = self.deliver(self.step())
            self.answer(n, S("all", "doch %d" % i, re=last))
        self.assertEqual(self.st.state("2.0"), "du")
        s = self.step()
        self.assertEqual((s["do"], s["thread"]), ("stop", "2.0"))
        self.assertIn("nicht einig", s["why"])

    def test_limits_of_e31(self):
        self.assertEqual(self.step(busy={"d"})["do"], "wait")
        self.assertIn("Kontingent", self.step(room=lambda a: False)["why"])
        self.assertIn("schon 0 Nachrichten", self.step(limit=0)["why"])
        self.assertFalse(talk.has_room("claude", [{"id": "claude", "windows": [{"used_pct": 96}]}]))
        self.assertTrue(talk.has_room("claude", [{"id": "codex", "windows": [{"used_pct": 99}]}]))
        for _ in range(6):
            self.st.add("review", ask=talk.HEAD_ONLY + "x")
        self.assertEqual(self.step()["do"], "stop")
        self.st.add("develop")                    # neue Runde
        self.assertEqual(self.step()["do"], "talk")

    def test_role_without_run_gets_it_at_start(self):
        self.st.r[2]["says"] = json.dumps([S("test", "Wie löst du 429 aus?", kind="frage"), S("test", "Stub auf 8089"), S("all", "Ports geändert")])
        self.assertIsNone(self.step(), "der Tester kommt noch")
        self.assertEqual(talk.next_step(self.st.agent_runs(), {"develop": ["d"]})["do"], "stop", "nicht besetzt")
        late = Store(("develop", []), ("review", [S("plan", "War das Absicht?", kind="frage")]))
        s = talk.next_step(late.agent_runs(), ROLES)
        self.assertEqual(s["do"], "stop", "der Planer startet nach dem Entwickeln nicht mehr")
        self.assertIn("nicht mehr", s["why"])
        p = talk.with_inbox("Auftrag", self.st.agent_runs(), "test")
        for w in ("Nr. 2.0, Frage vom Reviewer", "Nr. 2.1, Hinweis", "Nr. 2.2"):
            self.assertIn(w, p)
        self.assertEqual(talk.with_inbox("x" * 19400, self.st.agent_runs(), "test"), "x" * 19400)
        self.st.add("test")
        talk.mark(self.st, "T", p, 3)
        self.assertNotIn("Nr. 2.", talk.with_inbox("Auftrag", self.st.agent_runs(), "test"))
        self.assertIn("Nr. 2.2", talk.with_inbox("Auftrag", self.st.agent_runs(), "develop"), "an alle: jede Rolle einmal")
        self.assertNotIn("Nr. 2.2", talk.with_inbox("Auftrag", self.st.agent_runs(), "review"))

    def test_note_never_starts_a_run(self):
        self.st.r[2]["says"] = json.dumps([S("develop", "gut gemacht")])
        self.assertIsNone(self.step())
        self.assertEqual(self.st.state("2.0"), "wartet")

    def test_answer_only_in_text_counts_silence_does_not(self):
        n = self.deliver(self.step())
        self.st.r[n].update(status="fertig", reply="Ja, auch 503.")
        self.assertEqual(self.st.state("2.0"), "du")
        talk.adopt(self.st, "T")
        self.assertEqual(self.st.state("2.0"), "antwort")
        self.assertTrue(relay.load(self.st.r[n]["says"])[0]["auto"])
        talk.adopt(self.st, "T")
        self.assertEqual(len(relay.load(self.st.r[n]["says"])), 1)
        # ein Lauf, der abbricht, hat nicht geantwortet
        self.st = Store(("develop", []), ("review", [S("develop", "?", kind="frage")]))
        n = self.deliver(self.step())
        self.st.r[n].update(status="fehlgeschlagen", reply="halb")
        talk.adopt(self.st, "T")
        self.assertIn("endete mit «fehlgeschlagen»", self.step()["why"])

    def test_you_decide_or_close(self):
        act = lambda **b: talk.act(self.st, dict({"ticket": "T", "thread": "2.0"}, **b), self.send, str, lambda *a, **k: self.log.append((a, k)))
        for bad in ({"do": "x"}, {"do": "decide", "text": " "}, {"do": "send", "thread": "9.9"}, {"do": "send", "thread": "x"}):
            with self.assertRaises(UserError):
                act(**bad)
        r = act(do="decide", text="Nur 429.")
        self.assertIn("Nur 429.", self.st.r[r["run"]]["ask"])
        self.assertEqual(talk.parse(self.st.r[r["run"]]["ask"])[0]["text"], "Nur 429.")
        self.st.r[r["run"]]["status"] = "fertig"
        self.assertEqual(self.st.state("2.0"), "geklärt")
        self.assertIn("Entscheid: Nur 429.", talk.inbox(self.st.agent_runs(), "test"))
        self.st.r[2]["says"] = json.dumps([S("develop", "?", kind="frage")])
        act(do="close")
        self.assertEqual(self.st.state("2.0"), "zu")
        self.assertIsNone(self.step())

    def test_answer_runs_are_no_steps_unless_they_change_something(self):
        head = lambda r: r.get("sha") or ""
        runs = [{"id": 1, "phase": "develop", "status": "fertig", "sha": "a"}, {"id": 2, "phase": "review", "status": "fertig"},
                {"id": 3, "phase": "develop", "status": "fertig", "sha": "a", "ask": talk.HEAD_ONLY + "x", "resume_of": "1"}]
        self.assertEqual([r["id"] for r in talk.steps(runs, head)], [1, 2])
        for ch in ({"sha": "b"}, {"result": {"dirty": 1}}, {"status": "läuft"}, {"findings": [1]}, {"ask": talk.HEAD_BACK + "x"}):
            self.assertEqual(len(talk.steps(runs[:2] + [dict(runs[2], **ch)], head)), 3, ch)

    def test_reviewer_retracts_only_by_agreeing(self):
        rev = {"id": 1, "phase": "review", "status": "fertig", "findings": [{"severity": "hoch"}]}
        ans = {"id": 2, "phase": "review", "status": "fertig", "findings": [], "ask": talk.HEAD_ONLY + "x", "resume_of": "1", "says": [S("all", "bleibt dabei", re="3.0")]}
        self.assertEqual(len(talk.steps([rev, ans], lambda r: "")), 1)
        ans["says"][0]["end"] = True
        self.assertEqual(len(talk.steps([rev, ans], lambda r: "")), 2)
        self.assertEqual(len(talk.steps([dict(rev, findings=[]), ans], lambda r: "")), 1)

    def test_dirt_of_a_reviewer_is_no_result_and_corrected_criteria_are(self):
        rev = {"id": 1, "phase": "review", "status": "fertig", "findings": [{"severity": "hoch"}]}
        ans = {"id": 2, "phase": "review", "status": "fertig", "findings": [], "result": {"dirty": 3}, "ask": talk.HEAD_ONLY + "x", "resume_of": "1", "says": []}
        self.assertEqual([r["id"] for r in talk.steps([rev, ans], lambda r: "")], [1])
        ak = lambda *st: [{"n": n, "text": "", "state": s} for n, s in enumerate(st, 1)]
        t1 = {"id": 1, "phase": "test", "status": "fertig", "criteria": ak("ok", "open", "ok")}
        t2 = {"id": 2, "phase": "test", "status": "fertig", "ask": talk.HEAD_ONLY + "x", "resume_of": "1", "criteria": ak("ok", "", "")}
        self.assertEqual(len(talk.steps([t1, t2], lambda r: "")), 1, "gleich beurteilt")
        got = talk.steps([t1, dict(t2, criteria=ak("unclear", "", ""))], lambda r: "")
        self.assertEqual({c["n"]: c["state"] for c in got[1]["criteria"]}, {1: "unclear", 2: "open", 3: "ok"}, "was er nicht neu meldet, gilt weiter")
        # mehrere Antworten hintereinander: verglichen wird mit dem, was gilt, nicht mit dem Rohstand der letzten Antwort
        t1 = dict(t1, criteria=ak("open", "open", "open"))
        got = talk.steps([t1, dict(t2, criteria=ak("", "ok", "")), dict(t2, id=3, resume_of="2", criteria=ak("", "", "ok"))], lambda r: "")
        self.assertEqual({c["n"]: c["state"] for c in got[-1]["criteria"]}, {1: "open", 2: "ok", 3: "ok"})
        late = dict(ans, id=3, resume_of="2", says=[S("all", "stimmt", end=True)])
        self.assertEqual([r["id"] for r in talk.steps([rev, ans, late], lambda r: "")], [1, 3], "erst abgelehnt, dann zugestimmt")

    def test_agreed_objection_to_the_plan_brings_the_new_plan_back(self):
        self.st = Store(("plan", []), ("develop", [S("plan", "Schritt 3 bricht AK2", kind="einwand")]))
        n = self.deliver(self.step())
        self.answer(n, S("all", "stimmt, Schritt 3 neu", re="2.0", end=True))
        self.st.r[n].update(summary="Plan\n\nSchritt 3: Pool")
        self.assertEqual(self.st.state("2.0"), "antwort")
        got = talk.steps([dict(r, says=relay.load(r["says"])) for r in self.st.agent_runs()], lambda r: "")
        self.assertEqual(sorted(r["id"] for r in got), [1, 2, 3], "der neue Plan ersetzt den alten")
        n = self.deliver(self.step())
        self.assertEqual(self.st.r[n]["resume_of"], "2")
        self.assertIn("> Schritt 3: Pool", self.st.r[n]["ask"])
        self.assertEqual([m["text"].split("\n")[0] for m in talk.parse(self.st.r[n]["ask"])], ["stimmt, Schritt 3 neu"])
        self.answer(n)
        self.assertEqual(self.st.state("2.0"), "einig")
        self.assertIsNone(self.step())

    def test_one_text_answers_the_whole_bundle(self):
        self.st.add("test", [S("develop", "Port?", kind="frage")])
        n = self.deliver(self.step())
        self.st.r[n].update(status="fertig", reply="503 ja, Port 8089.")
        talk.adopt(self.st, "T")
        self.assertEqual((self.st.state("2.0"), self.st.state("3.0")), ("antwort", "antwort"))

    def test_two_plans_are_compared_once(self):
        a, b = (dict(id=i, agent=x, phase="plan", status="fertig", gate="", summary="Plan " + x, ask="") for i, x in ((1, "p"), (2, "q")))
        self.assertEqual([r["id"] for r in talk.to_compare([a, b])], [2, 1])
        for runs in ([a], [a, dict(b, gate="ok")], [a, dict(b, status="läuft")], [a, b, dict(b, id=3, phase="develop")], [a, b, dict(b, id=3, ask=talk.HEAD_PLANS + "x")]):
            self.assertIsNone(talk.to_compare(runs))
        t = talk.compare_text(a, "Anna")
        self.assertIn("> Plan p", t)
        self.assertIn("tinyops-ask -d", t)


class InFlow(unittest.TestCase):
    """Der Ablauf klärt zuerst, dann gibt er weiter."""
    def test_talk_before_next_step_then_review_result_counts(self):
        st, calls = Store(("develop", []), ("review", [S("develop", "Absicht?", kind="frage")])), []

        def send(rid, text):
            calls.append(rid)
            return st.add(st.r[rid]["phase"], ask=text, status="läuft", resume_of=str(rid))
        desk = talk.Desk(st, lambda t: ROLES, lambda: set(), lambda a: True, send, str, lambda *a, **k: None)
        norm = lambda t: [ablauf.norm(dict(r, findings=[], criteria=[], active=r["status"] == "läuft")) for r in talk.steps(st.agent_runs(), lambda r: "")]
        ops = {"start": lambda task, s, role, parent: calls.append(role) or 99, "back": None, "again": None}
        tick = lambda: ablauf.tick(st, {"T": ROLES}, norm, ops, lambda *a, **k: None, talks=desk)
        ablauf.set_on(st, {"task": "T", "on": True}, lambda *a, **k: None)
        self.assertEqual(tick()[0]["do"], "talk")
        self.assertEqual((calls, tick()), ([1], []), "solange er antwortet, passiert nichts")
        st.r[3].update(status="fertig", says=json.dumps([S("all", "Ja", re="2.0")]))
        tick()
        st.r[4]["status"] = "fertig"
        tick()
        self.assertEqual(calls, [1, 2, "test"])
        self.assertEqual(ablauf.load(st)["T"]["acted"], 4)

    def test_stop_is_said_once_and_ends_with_your_answer(self):
        st, log = Store(("develop", []), ("review", [S("develop", "x", kind="einwand", sent=[1])])), []
        desk = talk.Desk(st, lambda t: ROLES, lambda: set(), lambda a: True, None, str, None)
        run = lambda: ablauf.tick(st, {"T": ROLES}, lambda t: [ablauf.norm(dict(r, findings=[], criteria=[], active=r["status"] == "läuft")) for r in st.agent_runs()],
                                  {"start": lambda *a: 9}, lambda *a, **k: log.append(k), talks=desk)
        ablauf.set_on(st, {"task": "T", "on": True}, lambda *a, **k: None)
        run(), run()
        self.assertEqual(len([k for k in log if k.get("do") == "stop"]), 1)
        self.assertIn("Du entscheidest", log[0]["why"])
        talk._edit(st, "2.0", lambda m: m.update(closed=True))
        ablauf.resume(st, "T")
        self.assertEqual(run()[0]["do"], "start")


class Helper(unittest.TestCase):
    @unittest.skipUnless(shutil.which("sh"), "sh fehlt")
    def test_command_kinds_and_wrong_calls(self):
        d = Path(tempfile.mkdtemp())
        (d / "s").write_text(agent_scripts.HELPERS["tinyops-say"])
        run = lambda *a: subprocess.run(["sh", str(d / "s")] + list(a), env=dict(os.environ, TINYOPS_RUN_DIR=str(d), TINYOPS_RUN_ID="7"), capture_output=True, text=True)
        ok = [("--frage", "reviewer", 'Gilt "das"?'), ("-e", "planer", "Schritt 3"), ("tester", "Stub"), ("--antwort", "12.0", "ja"), ("--einig", "Nr. 12.1")]
        bad = [("--frage", "alle", "x"), ("--antwort", "zwölf", "x"), ("--antwort", "12", "x"), ("--antwort", "12.0"), ("chef", "x"), ("--quatsch", "x"), ("planer",)]
        self.assertEqual([run(*a).returncode for a in ok + bad], [0] * 5 + [2] * 7)
        raw = json.dumps(relay.parse_says((d / "7.say").read_text()))
        got = relay.load(raw)
        self.assertEqual([(m["to"], m.get("kind"), m.get("re"), bool(m.get("end"))) for m in got],
                         [("review", "frage", None, False), ("plan", "einwand", None, False), ("test", None, None, False), ("all", None, "12.0", False), ("all", None, "12.1", True)])
        self.assertEqual(got[0]["text"], 'Gilt "das"?')
        self.assertEqual(len(relay.load(raw, wrong=True)), 7)
        self.assertEqual(len(json.loads(relay.dump(got, raw))), 12)


class Friction(unittest.TestCase):
    def test_counts_and_stays_anonymous(self):
        st = Store(("develop", []), ("review", [S("develop", "GEHEIM-7 im Kundenportal?", kind="frage", sent=[1]), S("?", "unbekannte Rolle")]))
        st.r[1].update(result=json.dumps({"dirty": 2}), checks="[]", ak=json.dumps([{"n": 1, "state": "open"}]), summary="Kundenportal fertig", qa=json.dumps([{"q": "x", "a": "y", "ts_q": 10, "ts_a": 5000}]))
        red = agent_scripts.parse_checks('{"cmd": "mvn test", "exit": 1, "secs": 3}\n{"cmd": "npm test", "exit": 1, "secs": 3}\n{"cmd": "npm test", "exit": 0, "secs": 3}')
        self.assertFalse([x for x in friction.collect([dict(st.r[1], checks=json.dumps(red[1:]))], [], 100) if x["id"] == "run.red"], "der jüngste Stand je Befehl zählt")
        self.assertTrue([x for x in friction.collect([dict(st.r[1], checks=json.dumps(red))], [], 100) if x["id"] == "run.red"])
        st.add("test", status="fehlgeschlagen", note="GEHEIM-7: Port 8081 belegt")
        audits = [{"action": "ablauf.step", "ok": True, "ts": 150, "detail": {"do": "stop", "why": "Lauf 12 (Test) endete"}}, {"action": "ablauf.step", "ok": True, "ts": 150, "detail": {"do": "start"}},
                  {"action": "te.start", "ok": False, "ts": 150, "detail": {"error": "Port 8081 belegt"}}, {"action": "te.start", "ok": False, "ts": 50, "detail": {}}]
        text, tips = friction.report(st.agent_runs(), audits, 100, 200, {"te.start": "Umgebung gestartet"})
        text = "\n".join(text)
        for k in ("run.dirty", "run.unproven", "run.open_ak", "run.noreport", "run.failed", "ask.slow", "talk.none", "talk.wrong", "flow.stop", "action.failed"):
            self.assertIn("| %s |" % k, text)
        self.assertIn("| action.failed | tinyops | Aktion schlug fehl | 1 | 1 |", text, "verglichen mit dem Zeitraum davor")
        self.assertNotIn("GEHEIM", text)
        self.assertNotIn("Kundenportal", text)
        self.assertIn("1 Frage", text)
        self.assertEqual(friction.report([], [], 100, 200), ([], []))
        self.assertEqual(tips, [], "einmal ist kein Muster")

    def test_all_known_kinds_have_a_text(self):
        import re
        src = (ROOT / "friction.py").read_text(encoding="utf-8")
        self.assertEqual(set(re.findall(r'hit\("([a-z_.]+)"', src)), set(friction.WHAT))


class InApp(unittest.TestCase):
    def setUp(self):
        base = Path(tempfile.mkdtemp())
        c = server.load_config(None)
        c.update(data_dir=str(base / "data"), connections=[], agents=[{"id": i, "name": i.title(), "kind": "claude", "connection": "local", "workdir": str(base)} for i in ("dev", "rev")])
        self.app = server.App(c, False, {}, base / "config.json", watchdog=False)
        self.st = self.app.store
        self.dev, self.rev = self.add("dev", "develop"), self.add("rev", "review", says=json.dumps([S("develop", "Absicht?", kind="frage")]))
        self.sent = []

        def cont(svc, b, **kw):
            self.sent.append((b, kw))
            old = self.st.agent_run(b["run"])
            new = self.add(old["agent"], old["phase"], ask=b["text"], resume_of=str(old["id"]))
            self.st.agent_run_update(old["id"], next_run=str(new))
            return {"id": new}
        self.app._agent_continue = cont

    def add(self, aid, phase, **kw):
        rid = self.st.agent_run_add(aid, "T-1", 1, "feature/T-1", "Titel")
        self.st.agent_run_update(rid, status="fertig", phase=phase, started=time.time() - 60, finished=time.time(), summary="Kurz: ok", **kw)
        return rid

    def test_click_view_thread_and_report(self):
        t = self.app.ablauf_view()["talks"]["T-1"][0]
        self.assertEqual((t["state"], t["can"], t["items"][0]["name"]), ("offen", True, "Rev"))
        r = self.app.agent_action("talk", {"ticket": "T-1", "thread": t["id"], "do": "send"})
        self.assertEqual((self.sent[0][0]["run"], self.sent[0][1]), (self.dev, {}))
        v = self.app.agents.run_view(self.st.agent_run(r["run"]))
        self.assertTrue(v["talk"])
        self.assertEqual([(m["kind"], m["nr"]) for m in v["thread"] if m["who"] == "relay"], [("Frage", t["id"])])
        self.app.agent_action("talk", {"ticket": "T-1", "thread": t["id"], "do": "decide", "text": "So lassen"})
        self.assertEqual(self.sent[1][1], {"same_only": True}, "der Reviewer nur in seiner Sitzung")
        self.assertEqual(self.app.ablauf_view()["talks"]["T-1"][0]["du"], "So lassen")
        self.assertIn("## Was nicht lief, wie es sollte", self.app.ux_report(7)["text"])

    def test_quota_covers_pushed_providers_without_asking(self):
        import aiquota
        self.app.uc = dict(self.app.uc, mistral=True)
        self.app._usage_cache = {"items": [{"id": "claude", "windows": [{"used_pct": 10}]}]}
        for name, new in (("load_push", lambda d: {}), ("mistral_item", lambda p: {"id": "mistral", "windows": [{"used_pct": 97}]})):
            self.addCleanup(setattr, aiquota, name, getattr(aiquota, name))
            setattr(aiquota, name, new)
        self.app.agents.agent("rev")["quota"] = "mistral"
        desk = self.app._talk_desk()
        self.assertEqual((desk.room("dev"), desk.room("rev"), desk.room("weg")), (True, False, True))

    def test_flow_delivers_by_itself(self):
        crew_ = {"T-1": {"develop": ["dev"], "review": ["rev"]}}
        import crew
        old, crew.load = crew.load, lambda store: crew_
        self.addCleanup(setattr, crew, "load", old)
        ablauf.set_on(self.app.store, {"task": "T-1", "on": True}, self.app.audit)
        self.assertEqual(self.app.ablauf_tick()[0]["do"], "talk")
        self.app.ablauf_tick()                    # er antwortete nur im Text: die Antwort geht trotzdem zurück
        self.assertEqual([b["run"] for b, _ in self.sent], [self.dev, self.rev])
        self.assertEqual(self.app.ablauf_view()["talks"]["T-1"][0]["state"], "geklärt")


if __name__ == "__main__":
    unittest.main()
