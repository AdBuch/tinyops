"""2026.51.3 (Wunsch vom 16.12.): Ablauf je Aufgabe. Fertige Läufe gehen mit ihrem Ergebnis an die nächste Rolle; du gibst den Plan frei
und nimmst ab; nach höchstens N Runden zurück ans Entwickeln hält der Ablauf an."""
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
import server  # noqa: E402
from common import UserError  # noqa: E402

ALL = {"plan": ["p"], "develop": ["d"], "review": ["r"], "test": ["t"]}


def R(i, phase, status="fertig", **kw):
    return dict({"id": i, "agent": phase[0], "phase": phase, "status": status, "active": status == "läuft", "gate": "", "parent": "", "findings": 0, "open": []}, **kw)


class Kv:
    def __init__(self): self.d = {}
    def kv_get(self, k): return self.d.get(k)
    def kv_set(self, k, v): self.d[k] = v


class Decide(unittest.TestCase):
    def d(self, runs, st=None, roles=ALL):
        return ablauf.decide(roles, runs, st or {})

    def test_start_and_wait(self):
        self.assertEqual(self.d([])["do"], "wait")
        self.assertEqual(self.d([R(1, "plan", "läuft")])["who"], "agent")

    def test_plan_needs_your_release(self):
        s = self.d([R(1, "plan")])
        self.assertEqual((s["do"], s["run"]), ("gate", 1))
        s = self.d([R(1, "plan", gate="ok"), R(2, "plan")])            # zwei Planer, einer freigegeben
        self.assertEqual((s["do"], s["role"], s["parent"]), ("start", "develop", 1))
        self.assertEqual(self.d([R(1, "plan", gate="ok")], roles={"plan": ["p"]})["do"], "stop")

    def test_develop_goes_to_review_then_test_then_you(self):
        self.assertEqual(self.d([R(1, "develop")])["role"], "review")
        self.assertEqual(self.d([R(1, "develop")], roles={"develop": ["d"], "test": ["t"]})["role"], "test")
        self.assertEqual(self.d([R(1, "develop")], roles={"develop": ["d"]})["do"], "done")
        s = self.d([R(1, "develop"), R(2, "review")])
        self.assertEqual((s["do"], s["role"], s["parent"]), ("start", "test", 1))     # Test prüft den Stand des Entwicklers
        self.assertEqual(self.d([R(1, "develop"), R(2, "review"), R(3, "test")])["do"], "done")

    def test_findings_go_back_and_reviewer_checks_again(self):
        s = self.d([R(1, "develop"), R(2, "review", findings=3)])
        self.assertEqual((s["do"], s["run"], s["src"]), ("back", 2, "review"))
        s = self.d([R(1, "develop"), R(2, "review", findings=3), R(3, "develop")], {"from": "review", "rounds_used": 1})
        self.assertEqual((s["do"], s["run"]), ("again", 3))
        s = self.d([R(1, "develop"), R(2, "review", findings=1)], {"rounds_used": 2})
        self.assertEqual((s["do"], s["who"]), ("stop", "du"))
        self.assertIn("Nach 2 Runden", s["why"])
        self.assertEqual(self.d([R(1, "develop"), R(2, "review", findings=1)], {"rounds": 0})["do"], "stop")

    def test_tester_disagrees(self):
        crit = [{"n": 2, "text": "Leere Liste", "state": "open", "note": "500 statt 200"}]
        s = self.d([R(1, "develop"), R(2, "test", open=crit)])
        self.assertEqual((s["do"], s["src"]), ("back", "test"))
        self.assertIn("AK2: Leere Liste (500 statt 200)", s["note"])
        s = self.d([R(1, "develop"), R(2, "test", open=crit), R(3, "develop")], {"from": "test", "rounds_used": 1})
        self.assertEqual((s["do"], s["role"], s["parent"]), ("start", "test", 3))

    def test_failed_run_stops_and_acted_is_not_repeated(self):
        self.assertEqual(self.d([R(1, "develop", "fehler")])["do"], "stop")
        self.assertEqual(self.d([R(1, "develop")], {"acted": 1})["do"], "wait")
        self.assertEqual(self.d([R(1, "develop")], {"acted": 1, "stop": "x"})["why"], "x")

    def test_norm_counts_only_important_findings(self):
        v = {"id": 4, "phase": "review", "status": "fertig", "findings": [{"severity": "hoch"}, {"severity": "klein"}, {"severity": "mittel"}],
             "criteria": [{"state": "ok"}, {"state": "unclear"}]}
        n = ablauf.norm(v)
        self.assertEqual((n["findings"], len(n["open"])), (2, 1))
        self.assertEqual(ablauf.pick(["a", "b"], {"a"}), "b")
        self.assertIsNone(ablauf.pick(["a"], {"a"}))


class Tick(unittest.TestCase):
    def setUp(self):
        self.kv, self.log, self.calls = Kv(), [], []
        self.runs = {"T": [R(1, "develop")]}
        self.audit = lambda *a, **k: self.log.append(a[0])

        def start(task, st, role, parent):
            self.calls.append(("start", role, parent)); return 10 + len(self.calls)
        self.ops = {"start": start, "back": lambda run, note: self.calls.append(("back", run)) or 20, "again": lambda run: self.calls.append(("again", run)) or None}

    def tick(self):
        return ablauf.tick(self.kv, {"T": ALL}, lambda t: self.runs.get(t, []), self.ops, self.audit)

    def test_off_does_nothing_on_hands_over_once(self):
        self.assertEqual(self.tick(), [])
        ablauf.set_on(self.kv, {"task": "T", "on": True, "key": "T-1"}, self.audit)
        did = self.tick()
        self.assertEqual((did[0]["do"], self.calls), ("start", [("start", "review", 1)]))
        self.assertEqual(self.tick(), [])                                # derselbe Lauf wird nicht zweimal weitergereicht
        st = ablauf.load(self.kv)["T"]
        self.assertEqual((st["acted"], st["key"]), (1, "T-1"))
        self.assertIn("→ Lauf 11", st["log"][-1]["text"])
        self.assertEqual(self.log, ["ablauf.set", "ablauf.step"])

    def test_back_counts_rounds_and_again_falls_back_to_new_review(self):
        ablauf.set_on(self.kv, {"task": "T", "on": True}, self.audit)
        self.runs["T"] = [R(1, "develop"), R(2, "review", findings=2)]
        self.tick()
        st = ablauf.load(self.kv)["T"]
        self.assertEqual((st["from"], st["rounds_used"]), ("review", 1))
        self.runs["T"].append(R(3, "develop"))
        self.tick()
        self.assertEqual(self.calls[-2:], [("again", 3), ("start", "review", 3)])      # Sitzung des Reviewers weg: neues Review
        self.assertNotIn("from", ablauf.load(self.kv)["T"])

    def test_error_stops_this_task_until_retry(self):
        ablauf.set_on(self.kv, {"task": "T", "on": True}, self.audit)

        def boom(*a):
            raise UserError("Kein freier Agent als Reviewer")
        self.ops["start"] = boom
        self.tick()
        st = ablauf.load(self.kv)["T"]
        self.assertIn("Kein freier Agent", st["stop"])
        self.assertEqual(self.tick(), [])
        self.ops["start"] = lambda *a: 99
        ablauf.set_on(self.kv, {"task": "T", "retry": True}, self.audit)
        self.assertEqual(self.tick()[0]["new_run"], 99)
        self.assertNotIn("stop", ablauf.load(self.kv)["T"])

    def test_validation_and_view(self):
        for bad in ({}, {"task": "T", "rounds": "x"}):
            with self.assertRaises(UserError):
                ablauf.set_on(self.kv, bad, self.audit)
        ablauf.set_on(self.kv, {"task": "T", "on": True, "rounds": 9}, self.audit)
        v = ablauf.view(self.kv, {"T": ALL}, lambda t: self.runs[t])
        self.assertEqual((v["T"]["rounds"], v["T"]["next"]["role"]), (5, "review"))


class InApp(unittest.TestCase):
    def setUp(self):
        base = Path(tempfile.mkdtemp())
        c = server.load_config(None)
        c.update(data_dir=str(base / "data"), agents=[{"id": i, "name": i, "kind": "custom", "connection": "local", "workspace_root": "/tmp", "cloud": False,
                                                        "command": "true {prompt_file}"} for i in ("pl", "dev")], connections=[])
        self.app = server.App(c, False, {}, base / "config.json", watchdog=False)
        self.app.crew_set({"task": "T-1", "roles": {"plan": ["pl"], "develop": ["dev"]}})
        st = self.app.store
        self.plan = st.agent_run_add("pl", "T-1", 7, "feature/T-1", "Titel")
        st.agent_run_update(self.plan, status="fertig", phase="plan", started=time.time() - 9, finished=time.time())

    def test_release_plan_starts_developer_with_plan(self):
        seen, svc = {}, self.app.agents
        real = self.app.agent_action

        def action(a, b):
            if a == "prompt":
                seen["b"] = dict(b)
                return {"prompt": "AUFTRAG", "allowed": True, "phase": "develop", "parent": b["parent"]}
            return real(a, b)
        self.app.agent_action = action
        svc.assign = lambda aid, task, pid, br, title: seen.update(assign=(aid, task, pid, br)) or 42      # Projekt 7 gibt es hier nicht
        svc.start = lambda rid, prompt, pid, br, phase, parent: seen.update(start=(prompt, pid, br, phase, parent)) or rid
        self.app.ablauf_set({"task": "T-1", "on": True, "key": "T-1", "title": "Titel"})
        self.assertEqual(self.app.ablauf_view()["ablauf"]["T-1"]["next"]["do"], "gate")
        self.assertNotIn("b", seen)                                       # ohne Freigabe startet nichts
        real("gate", {"run": self.plan, "gate": "ok"})
        self.assertEqual((seen["b"]["agent"], seen["b"]["phase"], seen["b"]["parent"], seen["b"]["project_id"], seen["b"]["branch"]),
                         ("dev", "develop", self.plan, 7, "feature/T-1"))
        self.assertEqual(seen["assign"], ("dev", "T-1", 7, "feature/T-1"))
        self.assertEqual(seen["start"], ("AUFTRAG", 7, "feature/T-1", "develop", self.plan))
        acts = [r["action"] for r in self.app.audit_log.rows(limit=5)]
        self.assertIn("ablauf.step", acts)

    def test_watchdog_calls_tick(self):
        self.assertIn("self.ablauf_tick()", (ROOT / "server.py").read_text(encoding="utf-8"))


class Page(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "node fehlt")
    def test_chain_and_plan_handover(self):
        harness = r"""
const fs = require('fs'), vm = require('vm');
const ctx = { LS: { get: (k, d) => d, set() {} }, document: { addEventListener() {}, querySelector: () => null }, esc: s => String(s ?? ''), ic: n => '',
  state: { flow: { phases: [] } }, view: 'weiche', FXID: null, matchMedia: () => ({ matches: false }), confirm: () => false };
vm.createContext(ctx);
vm.runInContext(process.argv.slice(1).map(f => fs.readFileSync(f, 'utf8')).join('') + ';this.stDecision=stDecision;this.wAblauf=wAblauf;this.wGo=wGo;this.setWAB=v=>{WAB=v};this.setCREW=v=>{CREW=v};', ctx);
const runs = [{ id: 5, agent: 'pl', agent_name: 'Pl', phase: 'plan', status: 'fertig', gate: '', ticket: 'T', project_id: 7 }];
ctx.AG = () => ({ runs, agents: [{ id: 'dev', name: 'Dev' }] }); ctx.fEntry = () => e; ctx.WSEL = 'T';
const e = { id: 'T', t: 'card', c: { id: 'T', key: 'T-1', title: 'x', items: [] }, d: { next: {} } };
ctx.setCREW({ T: { plan: ['pl'], develop: ['dev'] } });
const o = {};
let h = ctx.wAblauf(e); o.gateBtn = ctx.stDecision(e).includes('data-wgate="5"') && !h.includes('data-wgate'); o.off = h.includes('Einschalten');
let dlg = null; ctx.openAgentDlg = x => { dlg = x; }; ctx.agentRow = () => {}; ctx.toast = () => {};
ctx.wGo('develop'); o.noPlanAsked = dlg === null;                         // nicht freigegeben, «Abbrechen» → kein Dialog
runs[0].gate = 'ok'; ctx.wGo('develop'); o.parent = dlg && dlg.parent;
runs.push({ id: 6, agent: 'dev', agent_name: 'Dev', phase: 'develop', status: 'fertig', parent: '5', ticket: 'T' });
ctx.setWAB({ T: { on: true, rounds: 2, next: { do: 'start', why: 'Entwickelt: Review …' }, log: [{ ts: 1, text: 'x' }] } });
h = ctx.wAblauf(e); o.hand = h.includes('mit freigegebenem Plan'); o.on = h.includes('Ausschalten') && h.includes('Entwickelt: Review');
console.log(JSON.stringify(o));
"""
        r = subprocess.run(["node", "-e", harness, str(ROOT / "static" / "js" / "weiche.js"), str(ROOT / "static" / "js" / "stages.js")], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout), {"gateBtn": True, "off": True, "noPlanAsked": True, "parent": 5, "hand": True, "on": True})


if __name__ == "__main__":
    unittest.main()
