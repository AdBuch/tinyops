"""0.48: Fokus als Dashboard (Timeline «Heute», Werkzeuge, Befehlsleiste), Live-Aktualisierung über /api/events,
je Lauf Vorlage und vorgeschlagener Prompt (Daten für den Prompt-Verlauf in 0.51)."""
import http.client
import json
import os
import sys
import tempfile
import threading
import time
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("TINYOPS_HOME", tempfile.mkdtemp())
import events  # noqa: E402
import links  # noqa: E402
import prompt_log  # noqa: E402
import server  # noqa: E402
import timeline  # noqa: E402
import ui  # noqa: E402


def mk_app(demo=False, **extra):
    c = server.load_config(None)
    c.update(data_dir=tempfile.mkdtemp(), projects=[{"id": 1, "name": "dlp-core"}], **extra)
    return server.App(c, demo, {}, Path("/nonexistent/c.json"), watchdog=False)


NOW = time.mktime((2026, 12, 1, 14, 0, 0, 0, 0, -1))
DAY = timeline._day_start(NOW)


def run(i, agent, ticket, phase, status, started=None, finished=None, **kw):
    return dict({"id": i, "agent": agent, "ticket": ticket, "phase": phase, "status": status, "started": started, "finished": finished,
                 "created": started or NOW - 60}, **kw)


class Timeline(unittest.TestCase):
    def runs(self):
        return [
            run(9, "cl", "DLP-120", "develop", "läuft", NOW - 20 * 60),
            run(8, "cx", "DLP-103", "review", "fertig", NOW - 90 * 60, NOW - 50 * 60, findings="[]"),
            run(7, "cl", "DLP-103", "develop", "fertig", NOW - 5 * 3600, NOW - 4 * 3600, gate="ok", next_run="8"),
            run(6, "qw", "DLP-131", "test", "fehlgeschlagen", NOW - 3 * 3600, NOW - 2.8 * 3600),
            run(5, "cl", "DLP-77", "develop", "fertig", NOW - 30 * 3600, NOW - 29 * 3600, gate="ok"),        # gestern: kein Block heute
            run(4, "cl", "DLP-76", "develop", "fertig", NOW - 50 * 3600, NOW - 49.5 * 3600, gate="ok"),
            run(3, "cx", "DLP-11", "develop", "zugewiesen", created=NOW - 5 * 86400),                     # alt zugewiesen: nicht mehr als nächster Schritt
            run(2, "cl", "DLP-200", "develop", "zugewiesen", created=NOW - 600),
        ]

    def test_lanes_blocks_and_order(self):
        segs = [{"key": "DLP-131", "title": "Login", "s": NOW - 3600, "e": NOW - 3000, "open": False},
                {"key": "DLP-131", "title": "Login", "s": NOW - 2990, "e": NOW - 2400, "open": False}]
        tl = timeline.build(self.runs(), segs, {"cl": "Claude", "cx": "Codex", "qw": "Qwen"}, NOW, order=["cx", "cl", "qw"])
        self.assertEqual([l["name"] for l in tl["lanes"]], ["Codex", "Claude", "Qwen", "Du"])
        cl = tl["lanes"][1]["blocks"]
        kinds = sorted((b["key"], b["kind"]) for b in cl)
        self.assertEqual(kinds, [("DLP-103", "done"), ("DLP-120", "plan"), ("DLP-120", "run")])
        plan = next(b for b in cl if b["kind"] == "plan")
        self.assertAlmostEqual(plan["end"], NOW - 20 * 60 + 3600, delta=1)                 # Median aus 1 h, 1 h und 30 min (Claude, Entwickeln), ab Start
        self.assertEqual(tl["lanes"][2]["blocks"][0]["kind"], "fail")
        me = tl["lanes"][3]["blocks"]
        self.assertEqual([(b["key"], b["kind"]) for b in me], [("DLP-131", "done"), ("DLP-103", "wait")])   # zwei Abschnitte zu einem
        self.assertEqual(me[0]["end"], NOW - 2400)
        self.assertEqual(tl["focus_secs"], 600 + 590)
        self.assertLessEqual(tl["start"], NOW - 5 * 3600)

    def test_next_and_waits(self):
        tl = timeline.build(self.runs(), [], {"cl": "Claude", "cx": "Codex"}, NOW)
        nx = tl["next"]
        self.assertEqual(nx[0]["who"], "Du")
        self.assertIn("Review von Codex für DLP-103", nx[0]["text"])
        self.assertTrue(any("DLP-200 Entwickeln starten" in n["text"] for n in nx))
        self.assertFalse(any("DLP-11" in n["text"] for n in nx))
        eta = next(n for n in nx if n["key"] == "DLP-120")
        self.assertEqual(eta["who"], "Claude")
        self.assertIn("geschätzt aus 3 Läufen", eta["text"])
        self.assertEqual(tl["wait"]["today"], (150 + 50) * 60 / 2)   # Lauf 7 wartete 2,5 h bis zum Review, Lauf 8 wartet seit 50 min: Median
        self.assertEqual(tl["wait"]["now"], 1)

    def test_no_estimate_when_overdue(self):
        rs = [run(3, "cl", "A-1", "develop", "läuft", NOW - 4 * 3600)] + [run(i, "cl", "B-%d" % i, "develop", "fertig", NOW - 30 * 3600 - i * 3600,
                                                                          NOW - 30 * 3600 - i * 3600 + 600, gate="ok") for i in (1, 2)]
        tl = timeline.build(rs, [], {"cl": "Claude"}, NOW)
        self.assertEqual([b["kind"] for b in tl["lanes"][0]["blocks"]], ["run"])
        self.assertIn("länger als sonst", tl["next"][0]["text"])

    def test_waits_on_you_rules(self):
        self.assertTrue(timeline.waits_on_you({"status": "fertig", "phase": "develop", "ack": "1"}))
        self.assertFalse(timeline.waits_on_you({"status": "fertig", "phase": "review", "ack": "1"}))
        self.assertFalse(timeline.waits_on_you({"status": "fertig", "phase": "develop", "gate": "ok"}))
        self.assertFalse(timeline.waits_on_you({"status": "fertig", "phase": "develop", "next_run": "4"}))
        self.assertFalse(timeline.waits_on_you({"status": "läuft"}))

    def test_overview_has_timeline(self):
        app = mk_app(demo=True)
        rid = app.store.agent_run_add("a1", "DLP-7", 1, "feature/DLP-7", "Export")
        app.store.agent_run_update(rid, status="fertig", phase="develop", started=time.time() - 600, finished=time.time() - 60)
        tl = app.overview()["timeline"]
        self.assertTrue(tl and tl["lanes"][-1]["me"])
        self.assertTrue(any(b["key"] == "DLP-7" for l in tl["lanes"] for b in l["blocks"]))


class PromptLog(unittest.TestCase):
    class Svc:
        def __init__(self, d):
            self.store = links.Store(Path(d) / "t.db")
            self.d = Path(d)

        def tpl_dir(self):
            return self.d / "prompts"

        def tpl_path(self, name):
            own = self.tpl_dir() / (name + ".md")
            return own if own.is_file() else ROOT / "prompts" / (name + ".md")

    def setUp(self):
        self.svc = self.Svc(tempfile.mkdtemp())

    def test_same_text_is_marked(self):
        rid = self.svc.store.agent_run_add("a1", "DLP-7", 1, "b", "t")
        prompt_log.remember(self.svc, "a1", "DLP-7", "agent-task", "Auftrag X")
        prompt_log.apply(self.svc, self.svc.store.agent_run(rid), "Auftrag X\n")
        r = self.svc.store.agent_run(rid)
        self.assertEqual((r["tpl"], r["prompt_default"]), ("agent-task", "="))
        self.assertRegex(r["tpl_ver"], r"^[0-9a-f]{10}$")

    def test_edited_text_keeps_the_proposal_and_custom_version(self):
        (self.svc.tpl_dir()).mkdir()
        (self.svc.tpl_dir() / "agent-plan.md").write_text("Eigene Fassung {key}")
        rid = self.svc.store.agent_run_add("a2", "DLP-8", 1, "b", "t")
        prompt_log.remember(self.svc, "a2", "DLP-8", "agent-plan", "Vorschlag")
        prompt_log.apply(self.svc, self.svc.store.agent_run(rid), "Vorschlag, von Hand ergänzt")
        r = self.svc.store.agent_run(rid)
        self.assertEqual(r["prompt_default"], "Vorschlag")
        self.assertTrue(r["tpl_ver"].startswith("c:"))
        prompt_log.apply(self.svc, self.svc.store.agent_run(rid), "nochmal")       # einmal verbraucht: ändert nichts mehr
        self.assertEqual(self.svc.store.agent_run(rid)["prompt_default"], "Vorschlag")

    def test_old_or_other_proposal_is_ignored(self):
        rid = self.svc.store.agent_run_add("a1", "DLP-9", 1, "b", "t")
        prompt_log.remember(self.svc, "a1", "DLP-1", "agent-task", "anderes Ticket")
        prompt_log.remember(self.svc, "a1", "DLP-9", "agent-task", "alt")
        self.svc._proposed[("a1", "DLP-9")]["ts"] -= prompt_log.KEEP + 1
        prompt_log.apply(self.svc, self.svc.store.agent_run(rid), "x")
        self.assertEqual(self.svc.store.agent_run(rid)["tpl"], "")

    def test_prompt_info_remembers(self):
        src = (ROOT / "agents.py").read_text(encoding="utf-8")
        self.assertIn("prompt_log.remember(self, aid, ticket, template, prompt)", src)
        self.assertIn("prompt_log.apply(self, r, prompt)", src)


class Live(unittest.TestCase):
    def test_hub(self):
        h = events.Hub()
        v0 = h.version
        t0 = time.time()
        self.assertEqual(h.wait(v0, 0.2), (v0, []))
        self.assertGreaterEqual(time.time() - t0, 0.19)
        threading.Timer(0.1, h.publish, ("runs",)).start()
        v, topics = h.wait(v0, 3)
        self.assertEqual((v, topics), (v0 + 1, ["runs"]))
        self.assertTrue(all(h.join() for _ in range(events.MAX_LISTENERS)))
        self.assertFalse(h.join())
        h.leave()
        self.assertTrue(h.join())

    def test_store_reports_only_real_changes(self):
        got = []
        old = links.ON_RUNS
        links.ON_RUNS = got.append
        self.addCleanup(setattr, links, "ON_RUNS", old)
        st = links.Store(Path(tempfile.mkdtemp()) / "t.db")
        rid = st.agent_run_add("a", "K-1", 1, "b", "t")
        st.agent_run_update(rid, status="läuft")
        st.agent_run_update(rid, status="läuft")               # gleich: keine Meldung, sonst holt die Seite dauernd neu
        st.agent_run_delete(rid)
        self.assertEqual(got, ["runs", "runs", "runs"])

    def test_events_stream(self):
        app = mk_app()
        srv = ThreadingHTTPServer(("127.0.0.1", 0), server.make_handler(app))
        srv.daemon_threads = True
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.shutdown)
        port = srv.server_address[1]
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
        c.request("GET", "/api/events", headers={"Host": "127.0.0.1:%d" % port})
        r = c.getresponse()
        self.assertEqual(r.status, 200)
        self.assertTrue(r.getheader("Content-Type").startswith("text/event-stream"))
        self.assertEqual(r.fp.readline().strip(), b"retry: 3000")
        self.assertEqual(r.fp.readline().strip(), b"event: hello")
        r.fp.readline(), r.fp.readline()
        threading.Timer(0.2, lambda: app.store.agent_run_add("a", "K-2", 1, "b", "t")).start()
        self.assertEqual(r.fp.readline().strip(), b"event: change")
        self.assertEqual(json.loads(r.fp.readline().decode().split(":", 1)[1])["topics"], ["runs"])
        r.close()
        c.close()

    def test_paired_device_may_listen(self):
        src = (ROOT / "routes.py").read_text(encoding="utf-8")
        self.assertIn('if method == "GET" and path == "/api/events":', src)
        self.assertNotIn("/api/events", src.split("def _gate")[1].split("def ")[0])        # kein eigener Zugang: dieselben Regeln wie jede Abfrage


class Ui(unittest.TestCase):
    def test_parts_and_strings(self):
        js = ui.source(ROOT)
        for s in ("function tlHtml(", "function toolsHtml(", "function dayHtml(", "function heroRunHtml(", "function setPick(", "data-fpick",
                  "function cmdOpen(", "function cmdItems(", "(ev.ctrlKey || ev.metaKey)", "new EventSource('/api/events')", "if (!LIVE &&",
                  "Agenten warteten auf dich", "Als Nächstes", "data-tlrun", "data-dcopy", "'.wsbr code, .wsplain code'", "hasrun"):
            self.assertIn(s, js)
        html = (ROOT / "static" / "index.html").read_text(encoding="utf-8")
        for s in ('id="fStack"', 'id="fTl"', 'id="fTools"', 'id="cmdDlg"', 'id="cmdBtn"'):
            self.assertIn(s, html)
        self.assertLess(html.index('id="fStack"'), html.index('id="fMain"'))         # Stapel links, im DOM zuerst (j/k)

    def test_icons_used_exist(self):
        js = ui.source(ROOT)
        import re
        icons = set(re.findall(r"^  (\w+): '", js.split("const ICONS = {")[1].split("};")[0], re.M))
        used = set(re.findall(r"ic\('(\w+)'\)", js))
        self.assertEqual(sorted(used - icons), [])


if __name__ == "__main__":
    unittest.main()
