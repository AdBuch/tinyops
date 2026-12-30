"""2026.51.2 (Wunsch vom 16.12.): in der Weiche Details in der Mitte, links höchstens drei Aufgaben, je Agent ein Gesprächsreiter und
Agenten, die über tinyops miteinander sprechen (tinyops-say, zugestellt auf deinen Klick)."""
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
import agent_scripts  # noqa: E402
import relay  # noqa: E402
import server  # noqa: E402
import ui  # noqa: E402
from common import UserError  # noqa: E402

AGENTS = [{"id": i, "name": n, "kind": "custom", "connection": "local", "workspace_root": "/tmp", "cloud": False, "command": "true {prompt_file}"}
          for i, n in (("dev", "Dev"), ("rev", "Rev"), ("tst", "Tst"))]


def R(i, agent, phase, status="fertig", **kw):
    return dict(id=i, agent=agent, phase=phase, status=status, ticket="T", **kw)


class Mem:
    """Ersatzspeicher mit agent_run, agent_runs, agent_run_update (AGENTS.md: Fachregeln ohne App prüfen)."""
    def __init__(self, runs): self.runs = {r["id"]: dict(r) for r in runs}
    def agent_run(self, i): return self.runs.get(i)
    def agent_runs(self, ticket=None): return sorted((r for r in self.runs.values() if ticket is None or r["ticket"] == ticket), key=lambda r: -r["id"])
    def agent_run_update(self, i, **kw): self.runs[i].update(kw)


class Rules(unittest.TestCase):
    def test_roles_and_messages(self):
        self.assertEqual([relay.role_of(w) for w in ("Entwickler", "tester", "alle", "dev", "x")], ["develop", "test", "all", "develop", None])
        txt = '{"to": "entwickler", "text": "AK3 fehlt", "ts": 5}\nkaputt\n{"to": "chef", "text": "x"}\n{"to": "alle", "text": "  "}\n'
        self.assertEqual(relay.parse_says(txt), [{"to": "develop", "text": "AK3 fehlt", "ts": 5, "sent": []}])
        self.assertEqual(relay.load("kein json"), [])

    def test_compose_and_parse_ask(self):
        a = relay.compose("Rev", "review", 12, "Zeile 4: Rückgabe fehlt\nund mehr")
        self.assertEqual(relay.parse_ask(a), {"kind": "from", "name": "Rev", "role": "review", "run": 12, "text": "Zeile 4: Rückgabe fehlt\nund mehr"})
        self.assertEqual(relay.parse_ask(relay.compose_all("Bitte rebasen")), {"kind": "all", "text": "Bitte rebasen"})
        self.assertIsNone(relay.parse_ask("Mach weiter"))

    def test_targets(self):
        runs = [R(1, "dev", "develop"), R(2, "rev", "review"), R(3, "dev2", "develop", "läuft"), R(4, "tst", "test"), R(5, "dev", "develop")]
        picks, skipped = relay.targets(runs, "develop")
        self.assertEqual(([p["id"] for p in picks], skipped), ([5], []))                # Entwickler ist, wer zuletzt entwickelt hat
        self.assertEqual(relay.targets(runs + [R(6, "dev2", "develop", "läuft")], "develop"), ([], [{"agent": "dev2", "run": 6, "why": "arbeitet noch"}]))
        picks, _ = relay.targets([R(1, "dev", "develop"), R(2, "rev", "review"), R(5, "dev", "develop")], "develop")
        self.assertEqual([p["id"] for p in picks], [5])                                  # beim Agenten der jüngste Lauf
        picks, skipped = relay.targets(runs, "all", exclude_agent="rev")
        self.assertEqual(sorted(p["agent"] for p in picks), ["dev", "tst"])
        self.assertEqual(relay.targets(runs, "review", exclude_agent="rev"), ([], []))  # sich selbst schreibt man nicht
        with self.assertRaisesRegex(UserError, "An wen"):
            relay.targets(runs, "chef")

    def test_deliver_reports_who_got_it(self):
        sent = []
        send = lambda rid, text: sent.append((rid, text)) or {"id": 100 + rid}
        done, skipped = relay.deliver([R(1, "dev", "develop"), R(2, "tst", "test", "läuft")], "all", "Hallo", send)
        self.assertEqual((sent, [d["new_run"] for d in done], skipped[0]["agent"]), ([(1, "Hallo")], [101], "tst"))
        with self.assertRaisesRegex(UserError, "noch keinen Lauf"):
            relay.deliver([R(1, "dev", "develop")], "test", "x", send)
        with self.assertRaisesRegex(UserError, "Nicht zugestellt: tst arbeitet noch"):
            relay.deliver([R(2, "tst", "test", "läuft")], "test", "x", send)

        def boom(rid, text):
            raise UserError("Sitzung weg")
        with self.assertRaisesRegex(UserError, "Sitzung weg"):
            relay.deliver([R(1, "dev", "develop")], "develop", "x", boom)

    def test_handle_say_once_and_forward_and_all(self):
        says = json.dumps([{"to": "develop", "text": "AK3 fehlt", "ts": 1, "sent": []}])
        st, sent, log = Mem([R(1, "dev", "develop"), R(2, "rev", "review", says=says)]), [], []
        send = lambda rid, text: sent.append((rid, text)) or {"id": 50 + len(sent)}
        name = {"dev": "Dev", "rev": "Rev"}.get
        audit = lambda *a, **k: log.append((a, k))
        out = relay.handle(st, {"run": 2, "say": 0}, name, send, audit)
        self.assertEqual(out["done"][0]["new_run"], 51)
        self.assertEqual(sent[0], (1, relay.compose("Rev", "review", 2, "AK3 fehlt")))
        self.assertEqual(relay.load(st.runs[2]["says"])[0]["sent"], [51])
        with self.assertRaisesRegex(UserError, "Schon zugestellt"):
            relay.handle(st, {"run": 2, "say": 0}, name, send, audit)
        relay.handle(st, {"run": 2, "to": "entwickler", "text": "Zwei Befunde"}, name, send, audit)
        self.assertTrue(sent[1][1].endswith("Zwei Befunde"))
        relay.handle(st, {"ticket": "T", "text": "Bitte rebasen"}, name, send, audit)
        self.assertEqual(sorted(r for r, _ in sent[2:]), [1, 2])                          # an alle: auch an den Reviewer
        self.assertEqual([a[0] for a, _ in log], ["agent.relay"] * 3)
        for bad in ({"run": 9, "say": 0}, {"run": 2, "say": 5}, {"run": 2, "to": "develop"}, {"run": 2, "to": "x", "text": "y"}, {"text": "y"}):
            with self.assertRaises(UserError):
                relay.handle(st, bad, name, send, audit)
        st.runs[2]["status"] = "läuft"
        with self.assertRaisesRegex(UserError, "erst, wenn"):
            relay.handle(st, {"run": 2, "to": "develop", "text": "y"}, name, send, audit)


class Helper(unittest.TestCase):
    @unittest.skipUnless(shutil.which("sh"), "sh fehlt")
    def test_tinyops_say_writes_what_tinyops_reads(self):
        d = Path(tempfile.mkdtemp())
        sh = d / "tinyops-say"
        sh.write_text(agent_scripts.HELPERS["tinyops-say"])
        env = dict(os.environ, TINYOPS_RUN_DIR=str(d), TINYOPS_RUN_ID="7")
        r = subprocess.run(["sh", str(sh), "entwickler", 'AK3: "leer" prüfen\nbitte'], env=env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(subprocess.run(["sh", str(sh), "chef", "x"], env=env, capture_output=True).returncode, 2)
        got = relay.parse_says((d / "7.say").read_text())
        self.assertEqual((got[0]["to"], got[0]["text"]), ("develop", 'AK3: "leer" prüfen bitte'))
        self.assertIn('"$R/{rid}.say"', (ROOT / "agent_scripts.py").read_text(encoding="utf-8"))      # beim Start weggeräumt
        self.assertIn('"$R/3.say"', agent_scripts.remote_report_script(3))
        self.assertIn("tinyops-say", (ROOT / "prompts" / "agent-tools.md").read_text(encoding="utf-8"))


class InApp(unittest.TestCase):
    def setUp(self):
        base = Path(tempfile.mkdtemp())
        c = server.load_config(None)
        c.update(data_dir=str(base / "data"), agents=AGENTS, connections=[])
        self.app = server.App(c, False, {}, base / "config.json", watchdog=False)
        st = self.app.store
        self.dev = st.agent_run_add("dev", "T-1", 1, "feature/T-1", "Link")
        st.agent_run_update(self.dev, status="fertig", phase="develop", started=time.time() - 60, finished=time.time())
        self.rev = st.agent_run_add("rev", "T-1", 1, "feature/T-1", "Link")
        st.agent_run_update(self.rev, status="fertig", phase="review", started=time.time() - 30, finished=time.time(),
                            says=json.dumps([{"to": "develop", "text": "AK3 fehlt", "ts": 1, "sent": []}]))

    def test_collected_message_is_in_thread_and_delivered_on_click(self):
        v = self.app.agents.run_view(self.app.store.agent_run(self.rev))
        self.assertEqual(v["says"][0]["to"], "develop")
        self.assertIn({"who": "agent", "to": "develop", "say": 0, "sent": [], "text": "AK3 fehlt", "run": self.rev}, v["thread"])
        calls = []
        self.app._agent_continue = lambda svc, b: calls.append(b) or {"id": 77, "session": True}
        out = self.app.agent_action("relay", {"run": self.rev, "say": 0})
        self.assertEqual((calls[0]["run"], out["done"][0]["new_run"]), (self.dev, 77))
        self.assertTrue(calls[0]["text"].startswith("[tinyops] Nachricht von Rev (Reviewer, Lauf %d):" % self.rev))
        last = self.app.audit_log.rows(limit=1)[0]
        self.assertEqual((last["action"], last["target"]), ("agent.relay", "T-1"))

    def test_relayed_ask_shows_sender(self):
        st = self.app.store
        nxt = st.agent_run_add("dev", "T-1", 1, "feature/T-1", "Link")
        st.agent_run_update(nxt, status="fertig", phase="develop", ask=relay.compose("Rev", "review", self.rev, "AK3 fehlt"), resume_of=str(self.dev))
        st.agent_run_update(self.dev, next_run=str(nxt))
        th = self.app.agents.run_view(st.agent_run(nxt))["thread"]
        rl = [m for m in th if m["who"] == "relay"]
        self.assertEqual((rl[0]["from"], rl[0]["from_role"], rl[0]["text"]), ("Rev", "review", "AK3 fehlt"))

    def test_collect_reads_say_file(self):
        rid = self.app.store.agent_run_add("tst", "T-1", 1, "feature/T-1", "Link")
        self.app.store.agent_run_update(rid, status="fertig", phase="test", started=time.time(), finished=time.time())
        rd = self.app.agents.run_dir
        rd.mkdir(parents=True, exist_ok=True)
        (rd / ("%d.say" % rid)).write_text('{"to": "alle", "text": "Universum läuft auf 8081", "ts": 3}\n')
        self.assertTrue(self.app.agents.collect(self.app.store.agent_run(rid)))
        self.assertEqual(relay.load(self.app.store.agent_run(rid)["says"])[0]["text"], "Universum läuft auf 8081")


class Page(unittest.TestCase):
    def test_wired(self):
        page, js = ui.page(ROOT), ui.script(ROOT)
        self.assertIn('id="wFx"', page)
        for s in ("function wFxDock", "wFxDock()", "function wSplit", "data-wtab", "data-wsay", "data-wfwd", "/api/agents/relay", "id=\"wAll\""):
            self.assertIn(s, js)

    @unittest.skipUnless(shutil.which("node"), "node fehlt")
    def test_three_tasks_and_one_tab_per_agent(self):
        """weiche.js in node mit Ersatz für Seite und Daten: welche drei Aufgaben links stehen und was in welchem Reiter steht."""
        harness = r"""
const fs = require('fs'), vm = require('vm');
const ctx = { LS: { get: (k, d) => d, set() {} }, document: { addEventListener() {}, querySelector: () => null },
  esc: s => String(s ?? ''), ic: n => '', state: { flow: { phases: [{ id: 'plan' }, { id: 'branch' }, { id: 'code' }] } }, view: 'weiche',
  FXID: null, matchMedia: () => ({ matches: false }) };
vm.createContext(ctx);
ctx.mdBox = t => String(t); ctx.mdHtml = ctx.mdBox; ctx.mdInl = ctx.mdBox;
vm.runInContext(process.argv.slice(1).map(f => fs.readFileSync(f, 'utf8')).join('') + ';this.wSplit=wSplit;this.wChat=wChat;this.WCHAT=WCHAT;', ctx);
const E = (id, phase, owner) => ({ id, t: 'card', c: {}, d: { phase, next: { owner, kind: 'do' } } }), o = {};
let s = ctx.wSplit([E('P1', 0, 'me'), E('A', 2, 'agent'), E('P2', 0, 'me'), E('Y1', 2, 'me'), E('Y2', 1, 'me')]);
o.top = s.top.map(e => e.id); o.more = s.more.map(e => e.id);
o.fewer = ctx.wSplit([E('P1', 0, 'me'), E('Y1', 2, 'me')]).top.map(e => e.id);
const run = (id, agent, phase, thread) => ({ id, agent, agent_name: agent, ticket: 'T', phase, phase_label: phase, status: 'fertig', thread });
const runs = [run(1, 'dev', 'develop', [{ who: 'agent', text: 'Fertig gebaut', run: 1 }]),
  run(2, 'rev', 'review', [{ who: 'agent', text: 'Zwei Befunde', run: 2 }, { who: 'agent', to: 'develop', say: 0, sent: [], text: 'AK3 fehlt', run: 2 }])];
ctx.wRuns = () => runs; ctx.AG = () => ({ runs, agents: [] });
const e = { id: 'T', t: 'card', c: {}, d: { next: {} } };
let h = ctx.wChat(e); o.tab = ctx.WCHAT.T; o.runde = h.includes('data-wsay="2:0"') && !h.includes('Fertig gebaut');
ctx.WCHAT.T = 'dev'; h = ctx.wChat(e); o.dev = h.includes('Fertig gebaut') && !h.includes('Zwei Befunde') && !h.includes('AK3 fehlt') && h.includes('data-run="1"');
ctx.WCHAT.T = 'rev'; h = ctx.wChat(e); o.rev = h.includes('Zwei Befunde') && !h.includes('Fertig gebaut'); o.tabs = (h.match(/data-wtab="/g) || []).length;
console.log(JSON.stringify(o));
"""
        r = subprocess.run(["node", "-e", harness, str(ROOT / "static" / "js" / "weiche.js"), str(ROOT / "static" / "js" / "stages.js")], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        o = json.loads(r.stdout)
        self.assertEqual((o["top"], o["more"]), (["Y1", "Y2", "A"], ["P1", "P2"]))   # du zuerst, dann was läuft, Planung zuletzt
        self.assertEqual(o["fewer"], ["Y1", "P1"])                                     # Planung rückt nach, wenn weniger als drei da sind
        self.assertEqual((o["tab"], o["runde"], o["dev"], o["rev"], o["tabs"]), ("runde", True, True, True, 3))


if __name__ == "__main__":
    unittest.main()
