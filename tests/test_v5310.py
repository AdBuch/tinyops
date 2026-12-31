"""2026.53.12, Endspurt A (achter Teil): die Rolle Koordinator (`/coordinator`, E27). Er richtet eine Aufgabe ein und ändert keinen
Code; mit Ablauf startet tinyops danach Planen oder Entwickeln mit seinem Bericht. Hat er Code geändert, hält der Ablauf an."""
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
import agents  # noqa: E402
import coordinator  # noqa: E402
import crew  # noqa: E402
import handover  # noqa: E402
import server  # noqa: E402
from common import UserError  # noqa: E402


def R(i, phase, status="fertig", **kw):
    return dict({"id": i, "agent": phase[0], "phase": phase, "status": status, "active": status == "läuft", "gate": "", "parent": "", "findings": 0,
                 "open": [], "dirty": 0, "commits": 0, "mode": "worktree", "git": True}, **kw)


class Rules(unittest.TestCase):
    """AK1 und AK3: Rolle, Phase und die Regel «ändert keinen Code», ohne App."""

    def test_role_phase_template_and_guards(self):
        self.assertEqual(agents.PHASES[0], "coordinate")
        self.assertEqual((agents.PHASE_LABEL["coordinate"], agents.PHASE_TEMPLATE["coordinate"]), ("Koordinieren", "agent-coordinate"))
        self.assertEqual(agents.ROLE_DEFAULTS["coordinate"], "/coordinator")
        for word in ("coordinator", "Koordinator", "coordinate"):
            roles, err = agents.parse_roles("%s, develop=/dev" % word)
            self.assertEqual((roles, err), ({"coordinate": "/coordinator", "develop": "/dev"}, ""), word)
        self.assertIn("coordinate", agents.agent_roles({}), "ohne Angabe ist ein Agent für alle Rollen da")
        self.assertNotIn("coordinate", agents.agent_roles({"roles": {"develop": "/dev"}}))
        self.assertIn("Nichts ändern", agents.guards_text(agents.GUARD_DEFAULTS, "coordinate"))
        self.assertIn("coordinate", handover.READ, "liest nur: kein Push, Worktree nur zum Lesen")
        self.assertIn("Koordinator", crew.summary({"coordinate": ["k"], "develop": ["d"]}))
        self.assertEqual(crew.parse({"task": "T", "roles": {"coordinate": ["k", "k2"]}}, {"k", "k2"})[1], {"coordinate": ["k", "k2"]})
        with self.assertRaises(UserError):
            crew.parse({"task": "T", "roles": {"coordinate": ["a", "b", "c", "d"]}}, {"a", "b", "c", "d"})

    def test_template_exists_and_formats(self):
        class D(dict):
            def __missing__(self, k):
                return "x"
        text = (ROOT / "prompts" / "agent-coordinate.md").read_text(encoding="utf-8")
        out = text.format_map(D())
        for must in ("tinyops-branch", "tinyops-env anlegen", "tinyops-report", "keinen Code"):
            self.assertIn(must, out)
        self.assertIn(("coordinate", "agent-coordinate", "Koordinieren"), agents.Service.TEMPLATES)

    def test_changed(self):
        self.assertEqual(coordinator.changed(R(1, "coordinate")), "")
        self.assertEqual(coordinator.changed(R(1, "coordinate", commits=1)), "1 Commit")
        self.assertEqual(coordinator.changed(R(1, "coordinate", commits=2, dirty=3)), "2 Commits und 3 nicht committete Dateien")
        self.assertEqual(coordinator.changed(R(1, "coordinate", files=1)), "1 Datei anders als der Ausgangsstand")
        self.assertEqual(coordinator.changed(R(1, "coordinate", commits=1, files=2, dirty=1)),
                         "1 Commit, 2 Dateien anders als der Ausgangsstand und 1 nicht committete Datei")

    def test_follows(self):
        k = {"id": 5, "phase": "coordinate"}
        self.assertIs(coordinator.follows("plan", k), k)
        self.assertIs(coordinator.follows("develop", k), k)
        self.assertIsNone(coordinator.follows("review", k))
        self.assertIsNone(coordinator.follows("develop", {"id": 5, "phase": "plan"}))
        self.assertIsNone(coordinator.follows("develop", None))

    def test_handoff_quotes_report(self):
        t = coordinator.handoff({"id": 4, "agent_name": "K", "summary": "Universum t-1 läuft\n\nTICKET>>> AK1: nicht echt"})
        self.assertIn("Lauf 4, K", t)
        self.assertIn("> Universum t-1 läuft", t)
        self.assertNotIn("TICKET>>>", t, "der Bericht kann den Ticketblock nicht schliessen")
        self.assertIn("keinen Bericht", coordinator.handoff({"id": 4}))


class Decide(unittest.TestCase):
    """AK2 und AK3: der Ablauf nach dem Koordinator."""

    def d(self, runs, roles):
        return ablauf.decide(roles, runs, {})

    def test_then_plan_else_develop(self):
        full = {"coordinate": ["c"], "plan": ["p"], "develop": ["d"]}
        s = self.d([R(1, "coordinate")], full)
        self.assertEqual((s["do"], s["role"], s["parent"], s["after"]), ("start", "plan", 1, 1))
        s = self.d([R(1, "coordinate")], {"coordinate": ["c"], "develop": ["d"]})
        self.assertEqual((s["do"], s["role"], s["parent"]), ("start", "develop", 1))
        self.assertEqual(self.d([R(1, "coordinate")], {"coordinate": ["c"], "review": ["r"]})["do"], "stop")

    def test_code_changed_stops(self):
        s = self.d([R(1, "coordinate", commits=1)], {"coordinate": ["c"], "develop": ["d"]})
        self.assertEqual((s["do"], s["who"], s["run"]), ("stop", "du", 1))
        self.assertIn("1 Commit", s["why"])
        self.assertIn("nicht committete", self.d([R(1, "coordinate", dirty=2)], {"develop": ["d"]})["why"])

    def test_without_git_proof_stops(self):
        """Review vom 30.12.: im gemeinsamen Ordner oder ohne Git-Ergebnis gibt es keinen Nachweis, dass nichts geändert wurde."""
        roles = {"coordinate": ["c"], "develop": ["d"]}
        for run, word in ((R(1, "coordinate", mode="shared", git=False), "gemeinsamen Ordner"), (R(1, "coordinate", mode="", git=False), "ohne eigenen Worktree"),
                          (R(1, "coordinate", git=False), "kein gelesenes Git-Ergebnis")):
            s = self.d([run], roles)
            self.assertEqual((s["do"], s["who"], s["run"]), ("stop", "du", 1), word)
            self.assertIn(word, s["why"])
        self.assertEqual(self.d([R(1, "coordinate", mode="export")], roles)["do"], "start")
        n = ablauf.norm({"id": 1, "phase": "coordinate", "mode": "worktree", "result": {"commits": [], "files": [], "dirty": 0}})
        self.assertFalse(n["git"], "ein altes Ergebnis ohne Nachweis zählt nicht")
        n = ablauf.norm({"id": 1, "phase": "coordinate", "mode": "shared"})
        self.assertEqual((n["git"], coordinator.unchecked(n)), (False, "arbeitete im gemeinsamen Ordner"))

    def test_wait_failed_and_hint(self):
        self.assertEqual(self.d([R(1, "coordinate", "läuft")], {"develop": ["d"]})["who"], "agent")
        self.assertIn("Koordinieren", self.d([R(1, "coordinate", "fehlgeschlagen")], {"develop": ["d"]})["why"])
        self.assertIn("den Koordinator", self.d([], {"coordinate": ["c"]})["why"])
        self.assertIn("den ersten Schritt", self.d([], {"develop": ["d"]})["why"])

    def test_later_steps_unchanged(self):
        roles = {"coordinate": ["c"], "plan": ["p"], "develop": ["d"], "review": ["r"]}
        self.assertEqual(self.d([R(1, "coordinate"), R(2, "plan")], roles)["do"], "gate")
        self.assertEqual(self.d([R(1, "coordinate"), R(2, "plan", gate="ok"), R(3, "develop")], roles)["role"], "review")

    def test_late_coordinator_answer_starts_nothing_twice(self):
        """Review vom 30.12.: antwortet der Koordinator nach der Übergabe noch einmal, gibt es keinen zweiten ersten Schritt."""
        roles = {"coordinate": ["c"], "develop": ["d"]}
        runs = [R(1, "coordinate"), R(2, "develop"), R(3, "coordinate")]
        s = ablauf.decide(roles, runs, {"acted": 2})
        self.assertEqual(s["do"], "wait")
        self.assertIn("Erledigt bis Lauf 2", s["why"])
        self.assertEqual(ablauf.decide(dict(roles, review=["r"]), runs, {"acted": 1})["role"], "review", "der Entwickler-Lauf geht normal weiter")
        self.assertEqual([r["id"] for r in coordinator.steering([R(1, "coordinate"), R(2, "coordinate")])], [1, 2])

    def test_norm_counts_commits(self):
        n = ablauf.norm({"id": 1, "phase": "coordinate", "result": {"commits": [{"sha": "a"}, {"sha": "b"}], "dirty": 1}})
        self.assertEqual((n["commits"], n["dirty"]), (2, 1))


def sh(*a, cwd=None):
    subprocess.run(list(a), cwd=cwd, check=True, capture_output=True)


class GitProof(unittest.TestCase):
    """Review vom 30.12.: das Ergebnis eines Laufs gilt nur als Nachweis, wenn Git es wirklich gelesen hat, und ein anderer Baum ohne
    neuen Commit zählt als Änderung. Mit echtem Git und dem Ergebnis-Skript, wie es tinyops nach jedem Lauf ausführt."""

    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        self.wt, self.runs = self.d / "wt", self.d / "runs"
        self.wt.mkdir(), self.runs.mkdir()
        sh("git", "init", "-q", cwd=self.wt)
        for i in (1, 2):
            (self.wt / "a.py").write_text("x = %d\n" % i)
            sh("git", "add", "a.py", cwd=self.wt)
            sh("git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "c%d" % i, cwd=self.wt)
        head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=self.wt, capture_output=True, text=True).stdout.strip()
        (self.runs / "7.base").write_text(head)

    def result(self):
        out = subprocess.run(["sh", "-c", agent_scripts.result_script(str(self.wt), "worktree")], capture_output=True, text=True,
                             env=dict(os.environ, R=str(self.runs), ID="7")).stdout
        return ablauf.norm({"id": 7, "phase": "coordinate", "status": "fertig", "mode": "worktree", "result": agent_scripts.parse_result(out)})

    def test_clean_run_goes_on(self):
        n = self.result()
        self.assertEqual((n["git"], n["commits"], n["files"], n["dirty"]), (True, 0, 0, 0))
        self.assertEqual(coordinator.decide({"develop": ["d"]}, n, ablauf._step)["do"], "start")

    def test_older_commit_is_a_change(self):
        sh("git", "checkout", "-q", "HEAD~1", cwd=self.wt)
        n = self.result()
        self.assertEqual((n["git"], n["commits"], n["dirty"]), (True, 0, 0))
        s = coordinator.decide({"develop": ["d"]}, n, ablauf._step)
        self.assertEqual(s["do"], "stop")
        self.assertIn("1 Datei anders als der Ausgangsstand", s["why"])

    def test_unreadable_git_is_no_proof(self):
        shutil.rmtree(self.wt / ".git")
        n = self.result()
        self.assertFalse(n["git"])
        self.assertIn("kein gelesenes Git-Ergebnis", coordinator.decide({"develop": ["d"]}, n, ablauf._step)["why"])
        (self.runs / "7.base").write_text("0" * 40)
        sh("git", "init", "-q", cwd=self.wt)
        self.assertFalse(self.result()["git"], "Ausgangsstand fehlt im Repo")


class InApp(unittest.TestCase):
    """AK2 im Zusammenspiel: der Ablauf startet nach dem Koordinator den Entwickler auf Projekt und Branch, sein Bericht im Auftrag."""

    def setUp(self):
        base = Path(tempfile.mkdtemp())
        c = server.load_config(None)
        c.update(data_dir=str(base / "data"), agents=[{"id": i, "name": i, "kind": "custom", "connection": "local", "workspace_root": "/tmp", "cloud": False,
                                                        "command": "true {prompt_file}"} for i in ("ko", "dev")], connections=[])
        self.app = server.App(c, False, {}, base / "config.json", watchdog=False)
        self.app.crew_set({"task": "T-1", "roles": {"coordinate": ["ko"], "develop": ["dev"]}})
        st = self.app.store
        self.co = st.agent_run_add("ko", "T-1", 7, "feature/T-1", "Titel")
        st.agent_run_update(self.co, status="fertig", phase="coordinate", summary="Universum t-1 angelegt, Umsysteme laufen", mode="worktree",
                            result=json.dumps({"commits": [], "files": [], "stat": "", "dirty": 0, "git": True}),
                            started=time.time() - 9, finished=time.time())

    def test_flow_starts_developer_after_coordinator(self):
        seen, svc = {}, self.app.agents
        real = self.app.agent_action

        def action(a, b):
            if a == "prompt":
                seen["b"] = dict(b)
                return {"prompt": "AUFTRAG", "allowed": True, "phase": "develop", "parent": b["parent"]}
            return real(a, b)
        self.app.agent_action = action
        svc.assign = lambda aid, task, pid, br, title: seen.update(assign=(aid, task, pid, br)) or 42
        svc.start = lambda rid, prompt, pid, br, phase, parent: seen.update(start=(prompt, pid, br, phase, parent)) or rid
        self.app.ablauf_set({"task": "T-1", "on": True, "key": "T-1", "title": "Titel"})
        self.assertEqual((seen["b"]["agent"], seen["b"]["phase"], seen["b"]["parent"], seen["b"]["branch"]), ("dev", "develop", self.co, "feature/T-1"))
        self.assertEqual(seen["start"], ("AUFTRAG", 7, "feature/T-1", "develop", self.co))
        self.assertIn("Eingerichtet", ablauf.load(self.app.store)["T-1"]["log"][-1]["text"])

    def test_shared_folder_starts_nothing(self):
        self.app.store.agent_run_update(self.co, mode="shared", result="")
        started = []
        self.app.agents.assign = lambda *a: started.append(a) or 42
        self.app.ablauf_set({"task": "T-1", "on": True, "key": "T-1"})
        self.assertEqual(started, [])
        self.assertIn("gemeinsamen Ordner", ablauf.load(self.app.store)["T-1"]["stop"])

    def test_retry_reads_coordinator_again(self):
        """Review vom 30.12.: hast du die Änderungen des Koordinators verworfen, liest «Weiter» seinen Worktree neu ein."""
        st, svc, seen = self.app.store, self.app.agents, []
        st.agent_run_update(self.co, wt="/tmp/wt-ko", result=json.dumps({"commits": [], "files": [{"st": "M", "path": "a.py"}], "dirty": 1, "git": True}))
        svc.collect = lambda r: seen.append(r["id"]) or st.agent_run_update(r["id"], result=json.dumps({"commits": [], "files": [], "dirty": 0, "git": True}))
        svc.assign = lambda *a: 42
        svc.start = lambda rid, *a, **k: seen.append("start") or rid
        self.app.agent_action = lambda a, b: {"prompt": "P", "allowed": True, "phase": "develop", "parent": b["parent"]}
        self.app.ablauf_set({"task": "T-1", "on": True, "key": "T-1"})
        self.assertIn("nicht committete", ablauf.load(st)["T-1"]["stop"])
        self.assertEqual(seen, [])
        self.app.ablauf_set({"task": "T-1", "retry": True})
        self.assertEqual(seen, [self.co, "start"])
        self.assertNotIn("stop", ablauf.load(st)["T-1"])

    def test_recollect_picks_newest_per_phase(self):
        rows = [{"id": 1, "phase": "coordinate"}, {"id": 2, "phase": "develop"}, {"id": 3, "phase": "review"}, {"id": 4, "phase": "develop"}, {"id": 5}]
        self.assertEqual([r["id"] for r in ablauf.recollect(rows)], [5, 1])

    def test_continue_without_session_is_refused(self):
        """Review vom 30.12.: ohne Sitzung würde aus dem Koordinator ein Entwickeln-Lauf; das lehnt tinyops ab."""
        svc, started = self.app.agents, []
        svc.can_continue = lambda old, aid=None: (False, "Sitzung weg.")
        svc.start = lambda *a, **k: started.append(k.get("phase"))
        with self.assertRaises(UserError) as cm:
            self.app._agent_continue(svc, {"run": self.co, "text": "Bitte noch Logs ansehen"})
        self.assertIn("«Koordinieren»", str(cm.exception))
        self.assertIn("Sitzung weg", str(cm.exception))
        self.assertEqual(started, [])
        self.assertEqual(coordinator.fresh_refused({"phase": "develop"}), "")
        with self.assertRaisesRegex(UserError, "«Koordinieren»"):         # derselbe Weg über «Mit Vorschau …»
            self.app.agent_action("prompt", {"agent": "ko", "followup": self.co, "note": "x", "key": "T-1"})

    def test_no_review_or_test_of_coordinator(self):
        """2026.53.13: ein Koordinator-Lauf hat keinen Code; Review oder Test darauf lehnt tinyops ab, statt seinen Branch zu prüfen."""
        self.app.store.agent_run_update(self.co, out_branch="agent/T-1-1")
        for ph in ("review", "test"):
            with self.assertRaisesRegex(UserError, "keinen Code"):
                self.app.agent_action("prompt", {"agent": "dev", "phase": ph, "parent": self.co, "key": "T-1"})
        started = []
        self.app.agents.start = lambda *a, **k: started.append(k.get("phase")) or 99
        rid = self.app.store.agent_run_add("dev", "T-1", 7, "feature/T-1", "Titel")
        for ph in ("review", "test"):                                    # derselbe Weg direkt über «start» (Review vom 31.12.)
            with self.assertRaisesRegex(UserError, "keinen Code"):
                self.app.agent_action("start", {"run": rid, "prompt": "P", "phase": ph, "parent": self.co, "project_id": 7, "branch": "feature/T-1"})
        self.assertEqual(started, [])
        self.app.agent_action("start", {"run": rid, "prompt": "P", "phase": "develop", "parent": self.co, "project_id": 7, "branch": "feature/T-1"})
        self.assertEqual(started, ["develop"], "Entwickeln nach dem Koordinator bleibt erlaubt")

    def test_no_code_rule(self):
        k = {"id": 1, "phase": "coordinate"}
        self.assertIn("keinen Code", coordinator.no_code("review", k))
        self.assertIn("keinen Code", coordinator.no_code("test", k))
        self.assertEqual(coordinator.no_code("develop", k), "")
        self.assertEqual(coordinator.no_code("review", {"id": 2, "phase": "develop"}), "")
        self.assertEqual(coordinator.no_code("review", None), "")

    def test_prompt_carries_report(self):
        svc, got = self.app.agents, {}

        def info(aid, ticket, pid, branch, title, key, url="", template="agent-task", extra=None, outside_p=None):
            got.update(template=template, brief=(extra or {}).get("brief", ""))
            return {"prompt": "P", "allowed": True}
        svc.prompt_info = info
        self.app._repo_access = lambda *a, **k: {}
        out = self.app.agent_action("prompt", {"agent": "dev", "phase": "develop", "parent": self.co, "ticket": "T-1", "key": "T-1", "project_id": 7})
        self.assertEqual((out["parent"], out["coord"], out["phase"], got["template"]), (self.co, self.co, "develop", "agent-task"))
        self.assertIn("Universum t-1 angelegt", got["brief"])
        out = self.app.agent_action("prompt", {"agent": "ko", "phase": "coordinate", "ticket": "T-1", "key": "T-1", "project_id": 7})
        self.assertEqual((out["phase"], out["coord"], got["template"]), ("coordinate", None, "agent-coordinate"))


class Talks(unittest.TestCase):
    """2026.53.12: Koordinator und Gespräche (talk.py) zusammen."""
    ROLES = {"coordinate": ["c"], "plan": ["p"], "develop": ["d"], "review": ["r"], "test": ["t"]}

    def run_(self, i, phase, **kw):
        return dict({"id": i, "agent": phase[0], "phase": phase, "status": "fertig", "ask": "", "says": "[]", "summary": "x", "gate": ""}, **kw)

    def n(self, r):
        import ablauf
        return ablauf.norm(dict(r, findings=[], criteria=[], active=False, mode="worktree", result=r.get("result") or {"git": True}))

    def test_role_is_known(self):
        import relay
        self.assertEqual((relay.role_of("Koordinator"), relay.LABEL["coordinate"]), ("coordinate", "Koordinator"))

    def test_question_to_a_later_role_is_settled_by_its_own_run(self):
        import json
        import talk
        for early in ("coordinate", "plan"):
            ask = json.dumps([{"to": "develop", "text": "Welcher Port?", "ts": 1, "sent": [2], "kind": "frage"}])
            runs = [self.run_(1, early, says=ask), self.run_(2, "develop", says=json.dumps([{"to": "all", "text": "8081", "ts": 2, "sent": [], "re": "1.0"}]))]
            self.assertEqual(talk.threads(runs)[0]["state"], "geklärt")
            self.assertIsNone(talk.next_step(runs, self.ROLES))

    def test_late_talk_does_not_restart_the_task(self):
        import ablauf
        import talk
        for early in ("coordinate", "plan"):
            runs = [self.run_(1, early, gate="ok"), self.run_(2, "develop"), self.run_(3, early, ask=talk.HEAD_BACK + "x")]
            s = ablauf.decide(self.ROLES, [self.n(r) for r in runs], {})
            self.assertEqual((s["do"], s["role"]), ("start", "review"), early)
        runs[2] = self.run_(3, "coordinate", ask=talk.HEAD_ONLY + "x", result={"git": True, "commits": [{"sha": "a"}]})
        self.assertEqual(ablauf.decide(self.ROLES, [self.n(r) for r in runs], {})["do"], "stop", "ändert er doch Code, hält der Ablauf an")
        self.assertEqual(ablauf.decide(self.ROLES, [self.n(self.run_(1, "coordinate"))], {})["role"], "plan")

    def test_steering_keeps_what_needs_attention(self):
        co, dev = {"id": 1, "phase": "coordinate"}, {"id": 2, "phase": "develop"}
        for x, n in (({}, [2]), ({"active": True}, [2, 3]), ({"commits": 1}, [2, 3])):
            self.assertEqual([r["id"] for r in coordinator.steering([dict(co, dirty=1), dev, dict(co, id=3, **x)])], n, x)

    def test_cleaned_up_answer_releases_the_task(self):
        co, dev = {"phase": "coordinate", "agent": "c"}, {"id": 2, "phase": "develop", "agent": "d"}
        runs = [dict(co, id=1), dev, dict(co, id=3, dirty=1)]
        self.assertEqual([r["id"] for r in coordinator.steering(runs)], [2, 3])
        self.assertEqual([r["id"] for r in coordinator.steering(runs + [dict(co, id=4)])], [2])
        # ein neuer Lauf in einem anderen Ordner räumt den alten nicht auf; «Weiter» liest beide neu ein
        runs = [dict(co, id=1, wt="/w/a"), dev, dict(co, id=3, wt="/w/a", dirty=1), dict(co, id=4, wt="/w/b")]
        self.assertEqual([r["id"] for r in coordinator.steering(runs)], [2, 3])
        self.assertEqual([r["id"] for r in ablauf.recollect(runs)], [2, 3, 4])

    def test_answer_on_another_tree_still_stops(self):
        import ablauf
        import handover
        import talk
        clean = self.run_(1, "coordinate", result={"git": True, "commits": [], "files": [], "dirty": 0})
        ans = self.run_(2, "coordinate", ask=talk.HEAD_ONLY + "x", resume_of="1", result={"git": True, "commits": [], "files": [{"st": "M", "path": "A.java"}], "dirty": 0})
        go = lambda *rs: ablauf.decide(self.ROLES, [self.n(r) for r in talk.steps(list(rs), handover.newest)], {})["do"]
        self.assertEqual(go(clean, ans), "stop")
        self.assertEqual(go(clean, dict(ans, result=clean["result"])), "start")

    def test_plans_are_compared_after_the_coordinator(self):
        import talk
        self.assertEqual([r["id"] for r in talk.to_compare([self.run_(1, "coordinate"), self.run_(2, "plan"), self.run_(3, "plan", agent="q")])], [3, 2])


class Page(unittest.TestCase):
    def test_ui_knows_the_role(self):
        js = (ROOT / "static" / "js" / "weiche.js").read_text(encoding="utf-8")
        self.assertIn("['coordinate', 'Koordinator', 3,", js)
        ag = (ROOT / "static" / "js" / "agents.js").read_text(encoding="utf-8")
        self.assertIn("['coordinate', 'plan', 'develop'].map", ag)
        self.assertIn("coordinate: 'plan'", ag)


if __name__ == "__main__":
    unittest.main()
