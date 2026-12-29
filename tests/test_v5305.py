"""2026.53.5: mehrere Reviewer am selben Stand, Review-Aufgaben getrennt vom eigenen Ablauf, Übergabe nur über Commits."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
os.environ.setdefault("TINYOPS_HOME", tempfile.mkdtemp())
import ablauf  # noqa: E402
import agent_scripts  # noqa: E402
import agents  # noqa: E402
import briefing  # noqa: E402
import crew  # noqa: E402
import handover  # noqa: E402
import reviewteam  # noqa: E402
import server  # noqa: E402
from common import UserError  # noqa: E402
from test_agents import GIT, git_repo  # noqa: E402

TWO = {"develop": ["d"], "review": ["r1", "r2"], "review_mode": "all", "test": ["t"]}


def R(i, phase, agent=None, status="fertig", **kw):
    return dict({"id": i, "agent": agent or phase[0], "phase": phase, "status": status, "active": status == "läuft", "gate": "", "parent": "",
                 "findings": 0, "open": [], "mode": "worktree", "dirty": 0, "resumes": True, "sha": ""}, **kw)


def F(path, line, sev="mittel", text="Text", **kw):
    return dict({"path": path, "line": line, "severity": sev, "text": text}, **kw)


class CrewMode(unittest.TestCase):
    def test_mode_only_with_two(self):
        known = {"a", "b"}
        self.assertEqual(crew.parse({"task": "T", "roles": {"review": ["a", "b"], "review_mode": "all"}}, known)[1], {"review": ["a", "b"], "review_mode": "all"})
        self.assertEqual(crew.parse({"task": "T", "roles": {"review": ["a"], "review_mode": "all"}}, known)[1], {"review": ["a"]})
        self.assertEqual(crew.panel({"review": ["a", "b"]}), [], "bisherige Besetzungen bleiben beim Ersatz")
        self.assertIn("alle prüfen", crew.summary(TWO))


class Merge(unittest.TestCase):
    def test_same_place_from_two_runs(self):
        g = reviewteam.merge([(1, [F("a.py", 10), F("a.py", 11, text="zweiter Punkt")]), (2, [F("a.py", 12, "hoch"), F("b.py", 10), F("a.py", 11, side="old")])])
        same = [x for x in g if len(x) > 1]
        self.assertEqual([[(r, i) for r, i, _ in x] for x in same], [[(2, 0), (1, 0)]], "schwerster zuerst, Punkte desselben Laufs bleiben getrennt")
        self.assertEqual(sum(len(x) for x in g), 5, "nichts geht verloren")
        self.assertEqual(len(reviewteam.merge([(1, [F("a", 0)]), (2, [F("a", 0)])])), 2, "ohne Zeile wird nichts zusammengelegt")

    def test_round_takes_newest_per_agent_on_same_commit(self):
        row = lambda i, a, sha, g="ready", st="fertig": {"id": i, "agent_id": a, "sha": sha, "status": st, "active": st == "läuft", "findings": [], "grade": {"grade": g, "label": g} if st == "fertig" else None}
        v = reviewteam.round_view([row(9, "a", "abc12345"), row(8, "b", "abc12345", "not_yet"), row(7, "a", "abc12345", "minor"), row(6, "c", "fff00000")])
        self.assertEqual((v["runs"], v["grade"], v["agree"]), ([8, 9], "not_yet", False))
        self.assertIsNone(reviewteam.round_view([]))

    def test_all_findings_arrive(self):
        """Der Auftrag überlebt den ganzen Weg bis in den Prompt, auch in einer neuen Sitzung (Review vom 29.12.)."""
        view = lambda i, n, size: {"id": i, "agent_name": "R%d" % i, "summary": "B" * 9000, "findings": [F("a%d_%d.py" % (i, k), k + 1, text="Befund%d_%d " % (i, k) + "y" * size) for k in range(n)]}
        dev = {"id": 1, "phase": "develop", "criteria": [{"n": k, "text": "z" * 200, "state": "open", "note": ""} for k in range(8)]}
        t = reviewteam.back_text([view(2, 10, 250), view(3, 10, 250)])
        for way in (briefing.followup, briefing.resume):
            got = way(dev, t)
            self.assertEqual([k for i in (2, 3) for k in range(10) if "Befund%d_%d " % (i, k) not in got], [])
            self.assertIn("Committe am Ende alles", got)
        # Viele offene Kriterien mit langen Notizen: der ganze Prompt passt trotzdem, der Schluss bleibt (Runde 6)
        full = {"id": 1, "phase": "develop", "criteria": [{"n": k, "text": "z" * 300, "state": "open", "note": "n" * 400} for k in range(20)]}
        t = reviewteam.back_text([view(2, 10, 350), view(3, 10, 350)], "", briefing.room(full))
        got = briefing.resume(full, t)
        self.assertLess(len(got) + briefing.PROMPT_FRAME, agents.MAX_PROMPT + 1)
        self.assertEqual(got.count("z" * 300), 20)
        self.assertIn("Committe am Ende alles", got)
        self.assertEqual(briefing.PROMPT_LIMIT, agents.MAX_PROMPT)
        t = reviewteam.back_text([view(i, 60, 900) for i in (2, 3, 4)], "n" * 5000)
        self.assertLessEqual(len(t), reviewteam.BUDGET)
        self.assertLessEqual(reviewteam.BUDGET, briefing.MAX_NOTE)
        self.assertIn("hatten hier keinen Platz", t)
        self.assertIn("Committe am Ende alles", briefing.followup(dev, t))
        self.assertTrue(t.startswith("Zurück ans Entwickeln nach dem Review"))
        c = server.load_config(None)
        c.update(data_dir=tempfile.mkdtemp(), agents=[], connections=[])
        svc = server.App(c, False, {}, Path(c["data_dir"]) / "c.json", watchdog=False).agents
        self.assertLess(len(svc.default_prompt("T", "K", "P", "b", mode="worktree", template="agent-followup", extra={"brief": briefing.followup(dev, t)})), agents.MAX_PROMPT)


class StartTeam(unittest.TestCase):
    """Entscheide beim Starten, ohne App."""
    def test_mr(self):
        seen = []

        def start(aid, sha):
            seen.append((aid, sha))
            if aid == "b":
                raise UserError("darf nicht")
            return {"id": len(seen), "agent": aid.upper(), "sha": sha or "abc"}
        r = reviewteam.start_mr(["a", "b", "a", "c"], start, str.upper, 3)
        self.assertEqual((seen, r["agent"], r["failed"]), ([("a", ""), ("b", "abc"), ("c", "abc")], "A, C", [{"agent": "B", "why": "darf nicht"}]))
        for ids in (["b"], ["a", "c", "d", "e"]):
            with self.assertRaises(UserError):
                reviewteam.start_mr(ids, start, str.upper, 3)

    def test_own(self):
        self.assertEqual(reviewteam.start_own(["a", "b"], lambda x: 5 if x == "a" else None, lambda x: 6, str), [5, 6])

        def boom(x):
            raise UserError("kaputt.")
        with self.assertRaises(UserError) as cm:
            reviewteam.start_own(["a", "b"], lambda x: 5 if x == "a" else None, boom, str.upper)
        self.assertIn("B startet nicht: kaputt. Schon gestartet: Lauf 5.", str(cm.exception))


class ByHand(unittest.TestCase):
    def test_who_starts(self):
        dev = R(1, "develop")
        self.assertEqual(reviewteam.by_hand(dev, ["a", "b"], {"a"}), ["b"])
        for d, want, busy in ((None, ["a", "b"], ()), (R(1, "review"), ["a", "b"], ()), (R(1, "develop", status="läuft"), ["a", "b"], ()), (R(1, "develop", dirty=1), ["a", "b"], ()),
                              (dev, [], ()), (dev, ["a", "b"], {"a", "b"})):
            with self.assertRaises(UserError):
                reviewteam.by_hand(d, want, busy)

    def test_one_round(self):
        m = lambda iid=1, sha="abcdef12": {"project_id": 7, "iid": iid, "sha": sha}
        reviewteam.one_round([m(), m(sha="abcdef1234")])
        for bad in ([], [m(), m(2)], [m(), m(sha="ffffffff")]):
            with self.assertRaises(UserError):
                reviewteam.one_round(bad)


class ReturnsTo(unittest.TestCase):
    def test_rules(self):
        row = lambda i, **kw: dict({"id": i, "status": "fertig", "ticket": "T", "phase": "review", "mr": "", "dev": 1}, **kw)
        dev = lambda x: {"id": x["dev"], "status": "fertig"}
        self.assertEqual(reviewteam.returns_to([row(2), row(3)], dev)["id"], 1)
        self.assertEqual(reviewteam.returns_to([row(2, phase="test")], dev)["id"], 1, "einzeln wie bisher")
        for bad in ([], [None], [row(2, status="läuft")], [row(2), row(3, mr="{}")], [row(2), row(3, ticket="U")], [row(2), row(3, phase="test")], [row(2), row(3, dev=9)]):
            with self.assertRaises(UserError):
                reviewteam.returns_to(bad, dev)
        with self.assertRaises(UserError):
            reviewteam.returns_to([row(2)], lambda x: {"id": 1, "status": "läuft"})


class DecideTeam(unittest.TestCase):
    def d(self, runs, st=None, roles=TWO, busy=()):
        return ablauf.decide(roles, runs, st or {}, busy)

    def test_all_start_and_all_are_awaited(self):
        s = self.d([R(1, "develop")])
        self.assertEqual((s["do"], s["agents"], s["parent"]), ("reviewers", ["r1", "r2"], 1))
        s = self.d([R(1, "develop"), R(2, "review", "r1", findings=2), R(3, "review", "r2", "läuft")], {"acted": 1})
        self.assertEqual(s["do"], "wait")
        self.assertIn("1 von 2", s["why"])

    def test_findings_go_back_together(self):
        runs = [R(1, "develop"), R(2, "review", "r1", findings=2), R(3, "review", "r2")]
        s = self.d(runs, {"acted": 1})
        self.assertEqual((s["do"], s["runs"], s["src"]), ("back", [2, 3], "review"))
        s = self.d(runs + [R(4, "develop")], {"acted": 3, "from": "review", "rounds_used": 1})
        self.assertEqual((s["do"], s["agents"], s["parent"]), ("reviewers", ["r1", "r2"], 4), "nach dem Nachbessern prüfen wieder alle")
        self.assertEqual(self.d(runs, {"acted": 1, "rounds_used": 2})["do"], "stop")
        s = self.d([R(1, "develop"), R(2, "review", "r1"), R(3, "review", "r2")], {"acted": 1})
        self.assertEqual((s["do"], s["role"], s["parent"]), ("start", "test", 1))

    def test_busy_reviewer_follows_later(self):
        self.assertEqual(self.d([R(1, "develop")], busy={"r2"})["agents"], ["r1"])
        runs = [R(1, "develop"), R(2, "review", "r1", findings=1)]
        s = self.d(runs, {"acted": 1}, busy={"r2"})
        self.assertEqual(s["do"], "wait", "ohne den zweiten geht nichts zurück")
        self.assertIn("r2", s["why"])
        self.assertEqual(self.d(runs, {"acted": 1})["agents"], ["r2"])

    def test_failed_reviewer_stops_and_retry_starts_only_him(self):
        runs = [R(1, "develop"), R(2, "review", "r1"), R(3, "review", "r2", "fehlgeschlagen")]
        s = self.d(runs, {"acted": 1})
        self.assertEqual((s["do"], s["run"]), ("stop", 3))
        self.assertEqual(self.d(runs, {"redo": 3})["agents"], ["r2"])

    def test_removed_reviewer_still_running(self):
        runs = [R(1, "develop"), R(2, "review", "r1"), R(3, "review", "r2"), R(4, "review", "weg", "läuft")]
        self.assertEqual(self.d(runs, {"acted": 1})["do"], "wait")
        runs[3] = R(4, "review", "weg", findings=3)
        self.assertEqual(self.d(runs, {"acted": 1})["do"], "start", "seine Befunde zählen nicht mehr")
        runs = [R(1, "review", "r1", sha="abcdef12"), R(2, "review", "r2", sha="abcdef12"), R(3, "review", "weg", "läuft", sha="abcdef12")]
        self.assertEqual(ablauf.decide_review(TWO, runs, {}, {"sha": "abcdef12"})["do"], "wait")

    def test_not_committed_is_not_handed_over(self):
        for roles in (TWO, {"develop": ["d"], "review": ["r1"]}, {"develop": ["d"], "test": ["t"]}):
            s = self.d([R(1, "develop", dirty=2)], roles=roles)
            self.assertEqual((s["do"], s["run"], s["src"], s["same"]), ("back", 1, "commit", True), roles)
            self.assertIn("git status", s["note"])
        self.assertEqual(self.d([R(1, "develop", dirty=2)], {"from": "test"})["src"], "test", "wohin es danach geht, bleibt")
        self.assertEqual(self.d([R(1, "develop", dirty=2)], {"rounds_used": 2})["do"], "stop")
        s = self.d([R(1, "develop", dirty=2, resumes=False, wt="/w/1")])
        self.assertEqual(s["do"], "stop", "ein neuer Worktree hätte das Offene nicht")
        self.assertIn("/w/1", s["why"])
        self.assertEqual(self.d([R(1, "develop", dirty=2, mode="shared")])["do"], "reviewers")

    def test_review_task(self):
        now, sha = {"sha": "abcdef12"}, "abcdef12"
        s = ablauf.decide_review(TWO, [], {}, now)
        self.assertEqual((s["do"], s["agents"]), ("reviewers", ["r1", "r2"]))
        runs = [R(1, "review", "r1", sha=sha), R(2, "review", "r2", "läuft", sha="99999999")]
        self.assertEqual(ablauf.decide_review(TWO, runs, {}, now)["do"], "wait", "ein laufender wird nie doppelt gestartet")
        runs = [R(1, "review", "r1", sha=sha, findings=5), R(2, "review", "r2", sha=sha)]
        s = ablauf.decide_review(TWO, runs, {}, now)
        self.assertEqual((s["do"], s["who"]), ("wait", "du"), "Befunde eines fremden MR gehen nie von selbst weiter")
        self.assertEqual(ablauf.decide_review(TWO, [], {}, {"sha": sha, "waiting": True})["who"], "other")


class Handover(unittest.TestCase):
    def test_need_and_tree(self):
        dev = {"phase": "develop", "mode": "worktree", "out_branch": "agent/T-1", "branch": "f", "status": "fertig", "result": {"commits": [{"sha": "bbb"}, {"sha": "aaa"}], "dirty": 1}}
        self.assertEqual(handover.need(dev, "review", "agent/T-1"), {"branch": "agent/T-1", "sha": "bbb"})
        self.assertEqual(handover.need(dev, "test", "feature/x")["sha"], "", "übernommen: der Commit kann dort anders heissen")
        self.assertIsNone(handover.need(dev, "develop", "agent/T-1"))
        t = handover.tree(dev)
        self.assertEqual((t["access"], t["branch"], t["commits"]), ("schreibt", "agent/T-1", 2))
        self.assertIn("nicht committet", t["warn"])
        t = handover.tree(dict(dev, phase="review"))
        self.assertEqual((t["access"], t["branch"]), ("liest", ""))
        self.assertIn("trotz Leseauftrag", t["warn"])
        self.assertEqual(handover.tree(dict(dev, phase="review", mode="api", result=None, mr={"iid": 4, "sha": "c" * 40}))["from"], "MR !4")

    def run_prep(self, repo, need):
        rd = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, rd, True)
        self.n = getattr(self, "n", 4) + 1
        sc = "R=%s; ID=5\n" % rd + agent_scripts.prepare_script("worktree", "'%s'" % repo, "'%s'" % rd, self.n, "agent/r-%d" % self.n, need.get("branch") or "nirgends", need=need) + 'git -C "$WD" rev-parse HEAD'
        r = subprocess.run(["sh", "-c", sc], capture_output=True, text=True)
        return r.returncode, r.stdout.strip()

    def test_reviewer_never_gets_another_commit(self):
        d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, d, True)
        a = git_repo(d / "a")
        g = lambda where, *x: subprocess.run(GIT + list(x), cwd=where, check=True, capture_output=True, text=True).stdout.strip()
        g(d, "clone", "-q", str(a), str(d / "b"))
        g(a, "checkout", "-q", "-b", "agent/T-1")
        (a / "neu").write_text("x")
        g(a, "add", "-A"), g(a, "commit", "-qm", "neu")
        sha = g(a, "rev-parse", "HEAD")
        g(a, "update-ref", "refs/merge-requests/3/head", sha)
        self.assertEqual(self.run_prep(a, {"branch": "agent/T-1", "sha": sha[:8]}), (0, sha))
        self.assertEqual(self.run_prep(d / "b", {"branch": "agent/fehlt", "sha": ""})[0], 50, "früher: still der HEAD")
        self.assertEqual(self.run_prep(d / "b", {"branch": "agent/T-1", "sha": sha[:8]}), (0, sha), "gepusht: einmal vom Remote geholt")
        self.assertEqual(self.run_prep(d / "b", {"branch": "main", "sha": sha[:8]})[0], 50, "Branch da, Commit fehlt darauf")
        c = d / "c"
        g(d, "clone", "-q", "--single-branch", "-b", "main", str(a), str(c))
        self.assertEqual(self.run_prep(c, {"ref": "refs/merge-requests/3/head", "sha": sha}), (0, sha), "MR: der Worktree steht von Anfang an auf dem Commit")
        self.assertEqual(self.run_prep(c, {"ref": "refs/merge-requests/9/head", "sha": "f" * 40})[0], 0, "nicht holbar: der Agent holt ihn wie bisher selbst")


AGENT = r"""#!/bin/sh
# Entwickler und Reviewer für den Durchlauf: liest nur den Auftrag und den eigenen Ordner
P="$2"; export GIT_AUTHOR_NAME=T GIT_AUTHOR_EMAIL=t@x GIT_COMMITTER_NAME=T GIT_COMMITTER_EMAIL=t@x
case "$1" in
  dev) if grep -q OFFEN "$P"; then echo offen > code.txt; exit 0; fi
       if grep -q "Befunde aller Reviewer" "$P"; then echo gut > code.txt; grep -c 'Nullfall' "$P" > befunde.txt; else echo schlecht > code.txt; fi
       git add -A; git commit -qm "Arbeit" ;;
  *)   if grep -q schlecht code.txt; then printf '%s\n' "Noch nicht" "" '```findings' "code.txt:1 | hoch | Nullfall fehlt, sagt $1" '```'; else echo "Bereit"; fi ;;
esac
"""


class Loop(unittest.TestCase):
    """Der ganze Ablauf mit echtem Git: ein Entwickler, zwei Reviewer, eine Runde zurück, danach ohne Befunde fertig."""
    def setUp(self):
        self.d = d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, d, True)
        git_repo(d / "ws" / "core", {"code.txt": "alt\n"})
        sc = d / "agent.sh"
        sc.write_text(AGENT)
        sc.chmod(0o755)
        c = server.load_config(None)
        ag = lambda i, r: {"id": i, "name": i.upper(), "kind": "custom", "connection": "local", "workspace_root": str(d / "ws"), "cloud": False, "command": "%s %s {prompt_file}" % (sc, r)}
        c.update(data_dir=str(d / "data"), projects=[{"id": 7, "name": "core", "data_class": "restricted", "workdir": "core", "path": "core"}], connections=[],
                 agents=[ag("dev", "dev"), ag("ra", "ra"), ag("rb", "rb")])
        self.app = server.App(c, False, {}, d / "config.json", watchdog=False)
        self.svc = self.app.agents
        self.svc.workdir = lambda a, pid: str(d / "ws" / "core")
        self.app.ticket_brief = lambda key, title="": {"key": key, "title": title, "status": "", "kind": "", "criteria": [], "description": "", "error": "", "url": "", "source": ""}

    def settle(self, n):
        end = time.time() + 40
        while time.time() < end:
            self.svc.poll(force=True)
            self.app.ablauf_tick()
            rs = sorted(self.svc.store.agent_runs(ticket="T-1"), key=lambda r: r["id"])
            if len(rs) >= n and not any(r["status"] in ("läuft", "zugewiesen") for r in rs):
                self.app.ablauf_tick()
                if len(self.svc.store.agent_runs(ticket="T-1")) == len(rs):
                    return [self.svc.run_view(r) for r in rs]
            time.sleep(0.3)
        self.fail([(r["id"], r["agent"], r["status"], r.get("note")) for r in rs] + [ablauf.load(self.app.store)])

    def test_dev_review_loop(self):
        self.app.crew_set({"task": "T-1", "roles": {"develop": ["dev"], "review": ["ra", "rb"], "review_mode": "all"}})
        rid = self.svc.assign("dev", "T-1", 7, "main", "Titel")
        self.svc.start(rid, "Bau es", 7, "main", phase="develop")
        # ein Co-Review desselben Schlüssels (MR) darf den Ablauf nicht stören
        mr = self.svc.store.agent_run_add("rb", "T-1", 7, "main", "!3")
        self.svc.store.agent_run_update(mr, status="fertig", phase="review", mr=json.dumps({"iid": 3, "project_id": 7}), findings=json.dumps([F("x", 1, "hoch")]))
        self.app.ablauf_set({"task": "T-1", "on": True, "key": "T-1", "title": "Titel"})
        rs = [r for r in self.settle(7) if not r["mr"]]
        self.assertEqual([(r["phase"], r["agent"]) for r in rs], [("develop", "dev"), ("review", "ra"), ("review", "rb"), ("develop", "dev"), ("review", "ra"), ("review", "rb")])
        self.assertEqual([len(r["findings"]) for r in rs if r["phase"] == "review"], [1, 1, 0, 0])
        dev2 = rs[3]
        self.assertIn("2 Reviewer an derselben Stelle", dev2["prompt_text"])
        self.assertIn("sagt ra", dev2["prompt_text"])
        self.assertIn("sagt rb", dev2["prompt_text"])
        for r in rs[1:3]:
            self.assertEqual((r["branch"], r["tree"]["access"], r["tree"]["warn"]), (rs[0]["out_branch"], "liest", ""))
        for r in rs[4:]:
            self.assertEqual(r["branch"], dev2["out_branch"])
        self.assertEqual(len({r["out_branch"] for r in rs}), 6, "jeder hat seinen eigenen Arbeitsbaum")
        st = ablauf.load(self.app.store)["T-1"]
        self.assertNotIn("stop", st)
        self.assertIn("Alle 2 Reviewer ohne wichtige Befunde", st["log"][-1]["text"])
        with self.assertRaises(UserError) as cm:
            self.app.agent_action("back", {"run": mr})
        self.assertIn("nicht an einen Entwickler", str(cm.exception))

    def test_open_work_is_never_lost(self):
        """Der Entwickler committet nicht und kann seine Sitzung nicht fortsetzen: nichts startet auf dem alten Stand (Review vom 29.12.)."""
        self.app.crew_set({"task": "T-1", "roles": {"develop": ["dev"], "review": ["ra", "rb"], "review_mode": "all"}})
        rid = self.svc.assign("dev", "T-1", 7, "main", "Titel")
        self.svc.start(rid, "OFFEN lassen", 7, "main", phase="develop")
        self.app.ablauf_set({"task": "T-1", "on": True, "key": "T-1", "title": "Titel"})
        r = self.settle(1)[0]
        stop = ablauf.load(self.app.store)["T-1"]["stop"]
        self.assertIn("nicht committet", stop)
        self.assertIn(r["wt"], stop)
        with self.assertRaises(UserError):
            self.app._ablauf_commit(rid, "committe")
        self.assertEqual(len(self.svc.store.agent_runs(ticket="T-1")), 1)
        self.app.ablauf_set({"task": "T-1", "retry": True})
        self.assertIn("nicht committet", ablauf.load(self.app.store)["T-1"]["stop"], "ohne Commit hält er wieder an")
        subprocess.run(GIT + ["commit", "-qam", "von Hand"], cwd=r["wt"], check=True)
        self.app.ablauf_set({"task": "T-1", "retry": True})
        rs = self.settle(3)
        self.assertEqual([x["agent"] for x in rs], ["dev", "ra", "rb"])
        for x in rs[1:]:
            self.assertEqual((Path(x["wt"]) / "code.txt").read_text(), "offen\n")

    def test_reviewers_by_hand(self):
        self.app.crew_set({"task": "T-1", "roles": {"develop": ["dev"], "review": ["ra", "rb"], "review_mode": "all"}})
        rid = self.svc.assign("dev", "T-1", 7, "main", "Titel")
        self.svc.start(rid, "Bau es", 7, "main", phase="develop")
        self.settle(1)
        out = self.app.agent_action("reviewers", {"run": rid, "key": "T-1"})
        self.assertEqual(len(out["ids"]), 2)
        self.settle(3)
        x = self.app.agent_action("back", {"runs": out["ids"]})
        self.assertIn("Befunde aller Reviewer", self.svc.store.agent_run(x["id"])["prompt"])
        self.svc.stop(x["id"])


class MrTeam(unittest.TestCase):
    """Fremder MR: mehrere Reviewer auf demselben Commit, Befunde gemeinsam als Entwürfe."""
    def setUp(self):
        import test_v5304
        self.s = test_v5304.Start("test_choice")
        self.s.setUp()
        self.app, self.ref = self.s.app, self.s.ref

    def test_start_on_same_commit(self):
        r = self.app.review_start(self.ref(agents=["lokal", "wolke", "lokal"], cloud_ok=True))
        self.assertEqual((len(r["runs"]), r["failed"], r["agent"]), (2, [], "Qwen, Wolke"))
        self.assertEqual(len({x["sha"] for x in r["runs"]}), 1)
        self.assertEqual(len({wd for _, wd in self.s.started}), 2, "jeder in seinem Ordner")

    def test_one_refused_others_run(self):
        r = self.app.review_start(self.ref(agents=["wolke", "lokal"]))
        self.assertEqual(([x["agent"] for x in r["runs"]], [f["agent"] for f in r["failed"]]), (["Qwen"], ["Wolke"]))
        for bad in (["wolke"], ["wolke", "getarnt"], ["a", "b", "c", "d"]):
            with self.assertRaises(UserError):
                self.app.review_start(self.ref(agents=bad))

    def test_moved_mr_is_not_mixed(self):
        heads = iter(["c0ffee1234567890"] * 2 + ["dddddddddddddddd"] * 4)
        self.app.client.mr = lambda p, i: {"sha": next(heads)}
        r = self.app.review_start(self.ref(agents=["lokal", "wolke"], cloud_ok=True))
        self.assertEqual(len(r["runs"]), 1)
        self.assertIn("neue Commits", r["failed"][0]["why"])

    def finish(self):
        r = self.app.review_start(self.ref(agents=["lokal", "wolke"], cloud_ok=True))
        ids = [x["id"] for x in r["runs"]]
        for i, sev in zip(ids, ("mittel", "hoch")):
            self.app.agents.store.agent_run_update(i, status="fertig", summary="Noch nicht", findings=json.dumps([F("a.txt", 1, sev, "von %d" % i)]))
        return ids

    def test_state_and_drafts_together(self):
        a, b = self.finish()
        st = self.app.review_state(self.ref())
        self.assertEqual((st["round"]["runs"], st["round"]["groups"]), ([a, b], [[[b, 0], [a, 0]]]))
        made, gone = [], []

        class G:
            def __init__(s, *x): pass
            def versions(s, p, i): return [{"id": 1, "head_commit_sha": "c0ffee1234567890"}]
            def version(s, p, i, v): return {"diffs": []}
            def drafts(s, p, i): return []
            def delete(s, *x): gone.append(x)
            def create(s, p, i, note, pos): made.append(note); return {"id": 100 + len(made)}
        self.app._rv_token = lambda: "tok-abcdefgh"
        with mock.patch("gitlab_review.Drafts", G):
            r = self.app.review_drafts(self.ref(picks=[{"run": a, "only": [0]}, {"run": b, "only": [0]}]))
        self.assertEqual((r["created"], len(made)), (2, 2))
        for i in (a, b):
            self.assertEqual([p["text"] for p in json.loads(self.app.agents.store.agent_run(i)["mr"])["placed"]], ["von %d" % i])
        self.assertEqual(self.app.review_copy({"picks": [{"run": a}, {"run": b}]})["count"], 2)

    def test_picks_of_other_state_are_refused(self):
        a, b = self.finish()
        mr = json.loads(self.app.agents.store.agent_run(b)["mr"])
        self.app.agents.store.agent_run_update(b, mr=json.dumps(dict(mr, sha="deadbeef")))
        with self.assertRaises(UserError):
            self.app.review_copy({"picks": [{"run": a}, {"run": b}]})


class Prompts(unittest.TestCase):
    def test_reviewer_is_not_told_to_push(self):
        c = server.load_config(None)
        c.update(data_dir=tempfile.mkdtemp(), agents=[], connections=[])
        svc = server.App(c, False, {}, Path(c["data_dir"]) / "c.json", watchdog=False).agents
        p = lambda t: svc.default_prompt("T", "K", "P", "b", mode="worktree", template=t, agent={"push": True})
        self.assertIn("nur zum Lesen", p("agent-prereview"))
        self.assertNotIn("am Ende pushst du", p("agent-prereview"))
        self.assertIn("am Ende pushst du", p("agent-task"))


if __name__ == "__main__":
    unittest.main()
