"""2026.50.2: Weiche (Experiment) – Rollen je Aufgabe (/api/crew) und der neue Tab in der Oberfläche."""
import json
import time
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("TINYOPS_HOME", tempfile.mkdtemp())
import routes  # noqa: E402
import server  # noqa: E402
import briefing  # noqa: E402
import crew  # noqa: E402
import ui  # noqa: E402
from common import UserError  # noqa: E402

AGENTS = [{"id": "dev", "name": "Dev", "kind": "custom", "connection": "local", "workspace_root": "/tmp", "cloud": False, "command": "true {prompt_file}"},
          {"id": "rev", "name": "Rev", "kind": "custom", "connection": "local", "workspace_root": "/tmp", "cloud": False, "command": "true {prompt_file}"},
          {"id": "p3", "name": "P3", "kind": "custom", "connection": "local", "workspace_root": "/tmp", "cloud": False, "command": "true {prompt_file}"},
          {"id": "p4", "name": "P4", "kind": "custom", "connection": "local", "workspace_root": "/tmp", "cloud": False, "command": "true {prompt_file}"}]


class Crew(unittest.TestCase):
    def setUp(self):
        self.base = Path(tempfile.mkdtemp())
        c = server.load_config(None)
        c.update(data_dir=str(self.base / "data"), agents=AGENTS, connections=[])
        self.app = server.App(c, False, {}, self.base / "config.json", watchdog=False)

    def test_set_read_and_audit(self):
        r = self.app.crew_set({"task": "T-1", "roles": {"plan": ["dev", "rev", "dev"], "develop": ["dev"], "test": []}})
        self.assertEqual(r["crew"]["T-1"], {"plan": ["dev", "rev"], "develop": ["dev"]})      # doppelt zählt einmal, leere Rollen fallen weg
        self.assertEqual(self.app.crew_view(), r["crew"])
        last = self.app.audit_log.rows(limit=1)[0]
        self.assertEqual((last["action"], last["target"]), ("crew.set", "T-1"))
        self.assertIn("Planer: dev, rev", last["detail"]["crew"])

    def test_limits_and_unknown_agents(self):
        with self.assertRaisesRegex(UserError, "Entwickler: höchstens 3"):          # 2026.50.3: Haupt-Agent und zwei Ersatz
            self.app.crew_set({"task": "T-1", "roles": {"develop": ["dev", "rev", "p3", "p4"]}})
        self.assertEqual(self.app.crew_set({"task": "T-1", "roles": {"develop": ["dev", "rev"]}})["crew"]["T-1"]["develop"], ["dev", "rev"])
        self.app.crew_set({"task": "T-1", "roles": {}})
        with self.assertRaisesRegex(UserError, "Planer: höchstens 3"):
            self.app.crew_set({"task": "T-1", "roles": {"plan": ["dev", "rev", "p3", "p4"]}})
        with self.assertRaisesRegex(UserError, "gibt es nicht"):
            self.app.crew_set({"task": "T-1", "roles": {"review": ["nope"]}})
        for bad in ({"roles": {}}, {"task": "x" * 121, "roles": {}}, {"task": "T-1"}, {"task": "T-1", "roles": {"plan": "dev"}}):
            with self.assertRaises(UserError):
                self.app.crew_set(bad)
        self.assertEqual(self.app.crew_view(), {})                                   # nichts davon wurde gespeichert

    def test_empty_removes_task(self):
        self.app.crew_set({"task": "T-1", "roles": {"review": ["rev"]}})
        self.app.crew_set({"task": "T-2", "roles": {"review": ["rev"]}})
        self.assertEqual(self.app.crew_set({"task": "T-1", "roles": {}})["crew"], {"T-2": {"review": ["rev"]}})

    def test_rules_without_app(self):
        """Die Regeln aus crew.py mit Ersatzspeicher, ohne App (AGENTS.md: Fachregeln mit Ersatzadaptern testbar)."""
        class Mem:
            def __init__(self): self.d = {}
            def kv_get(self, k): return self.d.get(k)
            def kv_set(self, k, v): self.d[k] = v
        log, st = [], Mem()
        out = crew.save(st, {"task": "A", "roles": {"test": ["x", "y"]}}, {"x", "y"}, lambda *a, **k: log.append((a, k)))
        self.assertEqual(out["crew"], {"A": {"test": ["x", "y"]}})
        self.assertEqual(log[0][0], ("crew.set", "A"))
        many = {"T%d" % i: {"plan": ["x"]} for i in range(crew.KEEP)}
        self.assertEqual(list(crew.merged(many, "neu", {"plan": ["x"]}))[-1], "neu")
        self.assertEqual(len(crew.merged(many, "neu", {"plan": ["x"]})), crew.KEEP)

    def test_broken_value_reads_empty(self):
        self.app.store.kv_set("crew", "kein json")
        self.assertEqual(self.app.crew_view(), {})

    def test_routes(self):
        self.assertIn(("GET", "/api/crew"), routes.EXACT)
        self.assertIn(("POST", "/api/crew"), routes.EXACT)


class Page(unittest.TestCase):
    def test_tab_view_and_parts(self):
        page = ui.page(ROOT)
        self.assertIn('data-view="weiche"', page)
        for el in ('id="viewWeiche"', 'id="wList"', 'id="wMain"', 'id="wDock"'):
            self.assertIn(el, page)
        self.assertIn("weiche", ui.PARTS)
        self.assertIn("weiche", ui.CSS_PARTS)
        js = ui.script(ROOT)
        for name in ("function renderWeiche", "/api/crew", "data-wrole", "data-wag"):
            self.assertIn(name, js)
        # Ein Platz je Funktion: die Testumgebung steht in der Aufstellung, nicht ein zweites Mal bei der Entscheidung
        self.assertNotIn("testBtns(", (ROOT / "static" / "js" / "weiche.js").read_text(encoding="utf-8"))


class ThreeTicks(unittest.TestCase):
    """2026.50.3: je Kriterium, was Entwickler und Tester gemeldet haben, neben deinem Haken; Widerspruch, wenn der Tester nicht bestätigt."""
    def setUp(self):
        c = server.load_config(None)
        c.update(data_dir=tempfile.mkdtemp(), projects=[{"id": 1, "name": "core"}])
        self.app = server.App(c, False, {}, Path("/nonexistent/c.json"), watchdog=False)
        st, crit = self.app.store, json.dumps([{"n": 1, "text": "Link öffnet"}, {"n": 2, "text": "Link läuft ab"}])
        self.dev = st.agent_run_add("a1", "T-7", 1, "feature/T-7", "Link")
        st.agent_run_update(self.dev, status="fertig", started=time.time() - 60, finished=time.time(), criteria=crit, phase="develop",
                            ak=json.dumps([{"n": 1, "state": "ok", "note": "LinkTest grün"}, {"n": 2, "state": "ok", "note": "ExpiryTest grün"}]))

    def rows(self):
        return [i for i in self.app.test_list("T-7")["items"] if i["source"] == "Kriterium"]

    def test_without_tester(self):
        r = self.rows()
        self.assertEqual([(x["dev"], x["test"], x["clash"]) for x in r], [("ok", None, False), ("ok", None, False)])
        self.assertEqual(r[0]["dev_note"], "LinkTest grün")

    def test_tester_contradicts(self):
        st = self.app.store
        t = st.agent_run_add("a2", "T-7", 1, "feature/T-7", "Link")
        st.agent_run_update(t, status="fertig", started=time.time() - 30, finished=time.time(), phase="test",
                            criteria=json.dumps([{"n": 1, "text": "Link öffnet"}, {"n": 2, "text": "Link läuft ab"}]),
                            ak=json.dumps([{"n": 1, "state": "ok", "note": "im System gesehen"}, {"n": 2, "state": "open", "note": "alter Link geht noch"}]))
        r = self.rows()
        self.assertEqual([(x["dev"], x["test"], x["clash"]) for x in r], [("ok", "ok", False), ("ok", "open", True)])
        self.assertEqual(r[1]["test_note"], "alter Link geht noch")
        self.assertEqual(self.app.test_list("T-7")["test_run"], t)

    def test_tester_brief_keeps_criteria_clean(self):
        run = self.app.agents.run_view(self.app.store.agent_run(self.dev)) if self.app.agents else None
        run = run or {"id": self.dev, "criteria": [{"n": 1, "text": "Link öffnet", "state": "ok", "note": "LinkTest grün"}, {"n": 2, "text": "Link läuft ab", "state": "", "note": ""}]}
        text = briefing.test_brief(run)
        self.assertEqual([m.group(2) for m in briefing.AK_LINE.finditer(text)], ["Link öffnet", "Link läuft ab"])     # nur die Kriterien selbst
        self.assertIn("- AK1: erfüllt («LinkTest grün»)", text)
        self.assertIn("widersprich", text)

    def test_prompts_ask_for_courage_and_counter_check(self):
        tools = (ROOT / "prompts" / "agent-tools.md").read_text(encoding="utf-8")
        test = (ROOT / "prompts" / "agent-test.md").read_text(encoding="utf-8")
        self.assertIn("meldest du «erfüllt»", tools)
        self.assertNotIn("besser als ein «erfüllt» ohne Beleg", tools)
        self.assertIn("Gegenprüfen", test)


class Lane(unittest.TestCase):
    """2026.50.3: Ersatz-Agenten, Branches und Worktrees, Gespräch und Kriterien in der Weiche."""
    def test_wired(self):
        js = (ROOT / "static" / "js" / "weiche.js").read_text(encoding="utf-8")
        for name in ("function wPickAgent", "function wTrees", "function wCriteria", "function wChat", "/api/agents/continue", "/api/agents/answer",
                     "/api/agents/back", "/api/test/check", "o.parent = dev.id"):
            self.assertIn(name, js)


class Archive(unittest.TestCase):
    """2026.50.4: fertige Aufgaben nur im Archiv; Feinschliff: Gespräch springt zum Neuesten, Prüfpunkt kopieren."""
    def test_wired(self):
        js = (ROOT / "static" / "js" / "weiche.js").read_text(encoding="utf-8")
        self.assertIn("e.d.next.kind !== 'done'", js)
        self.assertIn('id="wArch"', js)
        self.assertIn("ml.scrollTop = ml.scrollHeight", js)
        qa = (ROOT / "static" / "js" / "qa.js").read_text(encoding="utf-8")
        self.assertIn("data-qcopy", qa)
        self.assertIn("copyText(`${i.id} ${i.text}", qa)


if __name__ == "__main__":
    unittest.main()
