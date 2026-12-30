"""0.47: mehr Nutzungsdaten (lange angesehen, gescrollt, markiert, kopiert, Panels, Agenten-Läufe, Funktionen), Agentenpanel mit
«Jetzt» und Reitern, Review-Punkte für eine Runde wählen, Vorlagen der Phasen bearbeiten, Rückmeldung auf jeden Klick."""
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("TINYOPS_HOME", tempfile.mkdtemp())
import briefing  # noqa: E402
import server  # noqa: E402
import ui  # noqa: E402
import ux  # noqa: E402


def mk_app(demo=False):
    c = server.load_config(None)
    c.update(data_dir=tempfile.mkdtemp(), projects=[{"id": 1, "name": "dlp-core"}])
    return server.App(c, demo, {}, Path("/nonexistent/c.json"), watchdog=False)


class Tracking(unittest.TestCase):
    def setUp(self):
        self.log = ux.UxLog(Path(tempfile.mkdtemp()) / "t.db")

    def events(self):
        now = time.time()
        ev = []
        for i in range(5):
            ev.append({"k": "linger", "t": "button «Übernehmen»", "c": "agRun", "ts": now - 50 + i, "e": {"ms": 1800 + i * 100}})
        for i in range(7):
            ev.append({"k": "scroll", "t": "div.log", "ts": now - 40 + i, "e": {"max": 0.95, "n": 1}})
        for i in range(3):
            ev.append({"k": "select", "t": "code", "c": "fx", "ts": now - 30 + i, "e": {"n": "kurz"}})
        ev += [{"k": "copy", "t": "Ctrl+C", "ts": now - 20}, {"k": "copy", "t": "Knopf: Branch", "ts": now - 19}, {"k": "copy", "t": "Knopf: Branch", "ts": now - 18}]
        for i in range(3):              # Detailpanel auf, erste Aktion nach 6 s, zu
            ev += [{"k": "dialog", "t": "fx", "ts": now - 90 + i * 10, "e": {"s": "open"}},
                   {"k": "click", "t": "button «Kopieren»", "c": "fx", "ts": now - 90 + i * 10 + 6},
                   {"k": "dialog", "t": "fx", "ts": now - 90 + i * 10 + 8, "e": {"s": "close"}}]
        return ev

    def test_new_kinds_are_stored_and_analysed(self):
        ev = self.events()
        self.assertEqual(self.log.add_batch("s1", ev), len(ev))
        a = ux.analyse(self.log.events(0))
        self.assertEqual(len(a["linger"][("button «Übernehmen»", "agRun")]), 5)
        self.assertEqual(a["scroll"]["div.log"]["n"], 7)
        self.assertEqual(a["selects"][("code", "fx")], 3)
        self.assertEqual(a["copies"]["Knopf: Branch"], 2)
        self.assertEqual((a["dialogs"]["fx"]["open"], a["dialogs"]["fx"]["abandoned"]), (3, 0))
        self.assertEqual([round(x) for x in a["dialogs"]["fx"]["first"]], [6, 6, 6])
        h = " ".join(ux.hints(a))
        for s in ("dauert es im Median 6 s bis zur ersten Aktion", "lange angesehen und nicht geklickt", "Text markiert", "bis fast ganz unten gescrollt"):
            self.assertIn(s, h)

    def test_report_sections(self):
        self.log.add_batch("s1", self.events())
        a = ux.analyse(self.log.events(0))
        md = ux.report_md(a, 7, "0.47.0", extra=["## Agenten-Läufe (aus tinyops)", "x", ""])
        for s in ("## Lange angesehen, nicht geklickt", "## Gescrollt", "## Text markiert (nur wo, nie der Text)", "## Kopiert",
                  "| Dialog | geöffnet | ohne Aktion zu | Dauer Median | erste Aktion nach |", "## Agenten-Läufe (aus tinyops)"):
            self.assertIn(s, md)

    def test_no_text_is_kept(self):
        self.log.add_batch("s1", [{"k": "select", "t": "code", "e": {"n": "lang"}, "x": 0.5}])
        e = self.log.events(0)[0]
        self.assertEqual(e["extra"], {"n": "lang"})

    def test_agents_md(self):
        now = time.time()
        runs = [{"id": 1, "phase": "develop", "agent": "claude", "created": now - 7200, "started": now - 7200, "finished": now - 3600, "status": "fertig", "next_run": "2"},
                {"id": 2, "phase": "review", "agent": "codex", "created": now - 3000, "started": now - 3000, "finished": now - 2400, "status": "fertig"},
                {"id": 3, "phase": "test", "agent": "codex", "created": now - 100, "status": "fehlgeschlagen"},
                {"id": 4, "phase": "develop", "agent": "claude", "created": now - 90 * 86400, "status": "fertig"}]
        md = "\n".join(ux.agents_md(runs, now - 86400, now))
        self.assertIn("| Entwickeln | 1 | 60 min | 0 | 10 min |", md)
        self.assertIn("| Review | 1 | 10 min | 0 | – |", md)
        self.assertIn("| Test | 1 | – | 1 | – |", md)
        self.assertIn("Je Agent: claude 1, codex 2", md.replace("codex 2, claude 1", "claude 1, codex 2"))
        self.assertIn("ohne nächsten Lauf: 1", md)
        self.assertEqual(ux.agents_md(runs, now + 10, now), [])

    def test_features_md(self):
        now = time.time()
        rows = [{"action": "agent.assign", "ts": now, "ok": True}, {"action": "agent.assign", "ts": now, "ok": True},
                {"action": "flow.name", "ts": now, "ok": True}, {"action": "agent.assign", "ts": now, "ok": False},
                {"action": "alt", "ts": now - 30 * 86400, "ok": True}]
        md = ux.features_md(rows, now - 86400, {"agent.assign": "Agent zuweisen"})
        self.assertEqual(md[1], "Agent zuweisen 2×, flow.name 1×")
        self.assertEqual(ux.features_md(rows, now + 1), [])

    def test_ux_report_includes_them(self):
        app = mk_app()
        app.audit("flow.name", "DLP-1")
        rid = app.store.agent_run_add("a1", "DLP-7", 1, "feature/DLP-7", "Export")
        app.store.agent_run_update(rid, status="fertig", started=time.time() - 120, finished=time.time() - 60, phase="develop")
        text = app.ux_report(7)["text"]
        self.assertIn("## Agenten-Läufe (aus tinyops)", text)
        self.assertIn("## Funktionen (aus dem Verlauf)", text)


class PickFindings(unittest.TestCase):
    F = [{"path": "src/A.java", "line": 12, "text": "Retry fehlt", "severity": "hoch"},
         {"path": "src/B.java", "line": 0, "text": "Name unklar", "severity": "niedrig"}]

    def test_brief_with_pick_and_rest(self):
        run = {"id": 5, "phase_label": "Review", "agent_name": "R", "summary": "## Befund\n- alles"}
        b = briefing.back_to_dev(run, "bitte zuerst A", pick=self.F[:1], rest=self.F[1:])
        self.assertIn("## Review-Punkte für diese Runde (vom Menschen gewählt)", b)
        self.assertIn("- [hoch] `src/A.java:12`: Retry fehlt", b)
        self.assertIn("## Nicht in dieser Runde", b)
        self.assertIn("- [niedrig] `src/B.java`: Name unklar", b)
        self.assertIn("umsetzen nur die Punkte oben", b)
        self.assertLess(b.index("Retry fehlt"), b.index("Nicht in dieser Runde"))
        plain = briefing.back_to_dev(run, "")
        self.assertNotIn("Review-Punkte für diese Runde", plain)
        self.assertNotIn("umsetzen nur", plain)

    def runs(self):
        app = mk_app()
        st = app.store
        dev = st.agent_run_add("a1", "DLP-7", 1, "feature/DLP-7", "Export")
        st.agent_run_update(dev, status="fertig", phase="develop", started=time.time() - 60, finished=time.time() - 50)
        rev = st.agent_run_add("a2", "DLP-7", 1, "feature/DLP-7", "Export")
        st.agent_run_update(rev, status="fertig", phase="review", parent=dev, summary="## Befund\n- Retry fehlt",
                            findings=json.dumps(self.F), started=time.time() - 40, finished=time.time() - 30)
        sent = []
        app._agent_continue = lambda svc, b: (sent.append(b), {"id": 77, "session": True})[1]
        return app, dev, rev, sent

    def test_agent_back_with_pick(self):
        app, dev, rev, sent = self.runs()
        app._agent_back(app.agents, {"run": rev, "note": "nur A", "pick": self.F[:1], "rest": self.F[1:]})
        self.assertEqual(sent[0]["run"], dev)
        self.assertIn("Retry fehlt", sent[0]["text"].split("## Nicht in dieser Runde")[0])
        self.assertIn("Name unklar", sent[0]["text"].split("## Nicht in dieser Runde")[1])
        with self.assertRaises(server.UserError):
            app._agent_back(app.agents, {"run": rev, "pick": [{"path": "", "text": ""}]})        # gewählt, aber nichts Gültiges


class Templates(unittest.TestCase):
    def setUp(self):
        self.app = mk_app()
        self.svc = self.app.agents

    def test_list_save_use_reset(self):
        lst = self.app.prompt_templates()["templates"]
        self.assertEqual([t["id"] for t in lst], ["coordinate", "plan", "develop", "review", "test", "mr-review", "mr-review-api"])      # 2026.53.10: Koordinieren zuerst
        dev = next(t for t in lst if t["name"] == "agent-task")
        self.assertFalse(dev["custom"])
        self.assertTrue(dev["text"].strip())
        self.assertEqual(dev["missing"], [])
        out = self.app.prompt_templates({"name": "agent-task", "text": "Eigene Fassung für {key}: {title}"})
        self.assertTrue(out["custom"])
        self.assertIn("branch", out["missing"])
        p = self.svc.default_prompt("Export", "DLP-7", "dlp-core", "feature/DLP-7")
        self.assertIn("Eigene Fassung für DLP-7: Export", p)
        self.assertTrue(any(r["action"] == "prompt.template" and r["ok"] for r in self.app.audit_log.export()))
        out = self.app.prompt_templates({"name": "agent-task", "reset": True})
        self.assertFalse(out["custom"])
        self.assertNotIn("Eigene Fassung", self.svc.default_prompt("Export", "DLP-7", "dlp-core", "feature/DLP-7"))

    def test_refuses_bad_input(self):
        for b in ({"name": "../etc/passwd", "text": "x"}, {"name": "agent-tools", "text": "x"}, {"name": "agent-task", "text": "  \n"},
                  {"name": "agent-task", "text": "x" * 30001}):
            with self.assertRaises(server.UserError, msg=str(b)[:60]):
                self.app.prompt_templates(b)
        self.assertFalse(any(self.svc.tpl_dir().glob("*.md")) if self.svc.tpl_dir().exists() else False)

    def test_demo_cannot_save(self):
        app = mk_app(demo=True)
        with self.assertRaises(server.UserError):
            app.prompt_templates({"name": "agent-task", "text": "x"})

    def test_routes_and_device_gate(self):
        import routes
        self.assertIn(("GET", "/api/prompts/templates"), routes.EXACT)
        self.assertIn(("POST", "/api/prompts/template"), routes.EXACT)
        self.assertIn('"/api/prompts/template")', (ROOT / "routes.py").read_text(encoding="utf-8"))


class Ui(unittest.TestCase):
    def test_strings(self):
        js = ui.source(ROOT)
        for s in ("function runTabsHtml(", "data-rtab", "function fmtLog(", "agPickBack", "data-rpick", "function runNowHtml(",
                  "/api/prompts/templates", "/api/prompts/template", "data-tplopen", "function uxCopied(", "uxPanel('fx'",
                  "k: 'linger'", "k: 'scroll'", "k: 'select'", "k: 'copy'", "classList.add('is-busy')", "aria-busy", "Auf «Cherry-Pick» umgestellt", "RUNTAB[x.id] = 'talk'"):
            self.assertIn(s, js)
        self.assertIn('id="tplDlg"', (ROOT / "static" / "index.html").read_text(encoding="utf-8"))
        self.assertIn("button.is-busy", (ROOT / "static" / "app.css").read_text(encoding="utf-8"))

    def test_select_never_sends_the_text(self):
        src = (ROOT / "static" / "js" / "ux.js").read_text(encoding="utf-8")
        line = next(ln for ln in src.splitlines() if "k: 'select'" in ln)
        self.assertNotIn("toString()", line)


if __name__ == "__main__":
    unittest.main()
