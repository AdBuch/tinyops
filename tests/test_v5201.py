"""2026.52.1, Endspurt A (vierter Teil): `tinyops-branch anlegen`. Ein Agent legt im Lauf einen weiteren Branch unter agent/ an
(mit --wechseln steht er danach darauf); tinyops sammelt das ein und führt den Branch auf der Branch-Karte beim Lauf (E27).
Es wird nichts überschrieben, gelöscht oder gepusht."""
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
import branchmap as bm  # noqa: E402
import server  # noqa: E402

SHA = "0123456789abcdef0123456789abcdef01234567"
GOOD = ("agent/x", "agent/T-1-5-ui", "agent/a/b.c_d", "agent/a-", "agent/" + "y" * 194)
BAD = ("", "agent/", "main", "feature/T-1", "agent/../main", "agent/a..b", "agent/a//b", "agent/a/", "agent/a.", "agent/a.lock",
       "agent/a.lock/b", "agent/.x", "agent/a/.b", "agent/-x", "agent/a/-b", "agent/a b", 'agent/a"b', "agent/a:b", "agent/a~1", "agent/a^",
       "agent/a\\b", "agent/x\n", "agent/x\nmain", "agent/" + "y" * 195, "agent/a'b", "agent/$(id)")


def made(**kw):
    return json.dumps(dict({"created": "agent/T-1-5-ui", "sha": SHA, "from": "agent/T-1-5", "switched": 0, "reason": "UI getrennt", "ts": 9}, **kw))


def prop(**kw):
    return json.dumps(dict({"branch": "agent/T-1-5", "sha": SHA, "ahead": 2, "dirty": 0, "reason": "AK1 erfüllt", "ts": 9}, **kw))


class Rules(unittest.TestCase):
    def test_name_rule(self):
        for ok in ("agent/x", "agent/T-1-5-ui", "agent/a/b.c_d"):
            self.assertTrue(bm.agent_branch_ok(ok), ok)
        for bad in BAD:
            self.assertFalse(bm.agent_branch_ok(bad), bad)
        self.assertFalse(bm.agent_branch_ok(None))

    def test_may_switch(self):
        self.assertTrue(bm.may_switch("agent/T-1-5"))
        for no in ("", "agent/", "main", "feature/T-1", "develop", "agent/x\nmain", None):
            self.assertFalse(bm.may_switch(no), no)

    def test_parse_created(self):
        text = "\n".join([made(reason="alt"), prop(), made(created="agent/zwei", switched=1), made(reason="neu"), "kaputt",
                          made(created="main"), made(created="agent/../x"), made(sha="xyz"), made(switched=2), made(ts=1e300),
                          made(**{"from": "a\nb"})])
        got = bm.parse_created(text)
        self.assertEqual([(c["branch"], c["reason"], c["switched"]) for c in got], [("agent/zwei", "UI getrennt", True), ("agent/T-1-5-ui", "neu", False)])
        self.assertEqual(bm.parse_created(""), [])
        self.assertEqual(len(bm.parse_created("\n".join(made(created="agent/b%d" % i) for i in range(30)))), bm.MAX_CREATED)

    def test_creation_is_not_a_proposal(self):
        """Eine Zeile «angelegt» mit Grund wäre sonst ein Vorschlag mit leerem Branch (detached HEAD)."""
        self.assertIsNone(bm.parse_proposal(made()))
        self.assertEqual(bm.parse_proposal(prop() + "\n" + made())["branch"], "agent/T-1-5", "der Vorschlag davor gilt weiter")

    def test_collected(self):
        self.assertEqual(bm.collected(""), {})
        self.assertEqual(bm.collected("kaputt"), {})
        self.assertEqual(set(bm.collected(prop())), {"adopt"})
        self.assertEqual(set(bm.collected(made())), {"branches"})
        c = bm.collected(prop() + "\n" + made())
        self.assertEqual(json.loads(c["adopt"])["reason"], "AK1 erfüllt")
        self.assertEqual(json.loads(c["branches"])[0]["branch"], "agent/T-1-5-ui")

    def test_created_of_checks_again(self):
        good = json.loads(bm.collected(made())["branches"])
        self.assertEqual(bm.created_of({"branches": json.dumps(good)})[0]["branch"], "agent/T-1-5-ui")
        self.assertEqual(bm.created_of({"branches": json.dumps([dict(good[0], branch="main")])}), [])
        for raw in ("", "{kaputt", "{}", "3", '"x"', "[1, null]"):
            self.assertEqual(bm.created_of({"branches": raw}), [], raw)
        self.assertEqual(bm.created_of(None), [])

    def test_on_branch_map(self):
        branches = bm.collected(made() + "\n" + made(created="agent/T-1-5", reason="gleich wie der Lauf"))["branches"]
        runs = [{"id": 5, "agent": "a", "project_id": 1, "branch": "feature/T-1", "out_branch": "agent/T-1-5", "mode": "worktree",
                 "status": "fertig", "taken": "", "phase": "develop", "branches": branches}]
        ab = bm.build("T-1", None, runs, [], [])["repos"][0]["agent_branches"]
        self.assertEqual([a["branch"] for a in ab], ["agent/T-1-5", "agent/T-1-5-ui"], "der Branch des Laufs nicht doppelt")
        self.assertEqual((ab[1]["run"], ab[1]["created"]["from"], ab[1]["proposed"]), (5, "agent/T-1-5", None))
        self.assertNotIn("created", ab[0])

    def test_switched_branch_is_not_wrong(self):
        """Steht der Worktree des Laufs auf einem Branch, den der Lauf mit --wechseln angelegt hat, ist das kein «falscher Branch»."""
        run = {"out_branch": "agent/T-1-5", "mode": "worktree", "status": "fertig"}
        w = {"exists": True, "kind": "agent", "branch": "agent/T-1-5-ui", "on_ref": True, "pushed": None}
        self.assertEqual(bm.warnings(w, run), ["falscher Branch: agent/T-1-5-ui statt agent/T-1-5"])
        only_made = dict(run, branches=bm.collected(made())["branches"])
        self.assertEqual(bm.warnings(w, only_made), ["falscher Branch: agent/T-1-5-ui statt agent/T-1-5"], "nur angelegt, nicht gewechselt")
        switched = dict(run, branches=bm.collected(made(switched=1))["branches"])
        self.assertEqual(bm.warnings(w, switched), [])
        self.assertEqual(bm.warnings(dict(w, branch="agent/anders"), switched), ["falscher Branch: agent/anders statt agent/T-1-5"])

    def test_proposal_on_created_branch(self):
        run = {"out_branch": "agent/T-1-5", "taken": "", "adopt": prop(branch="agent/T-1-5-ui"), "branches": bm.collected(made(switched=1))["branches"]}
        p = bm.proposal_of(run)
        self.assertEqual((p["other"], p["created"], p["problems"]), (True, True, []))
        self.assertFalse(bm.proposal_of(dict(run, branches=""))["created"])


@unittest.skipUnless(shutil.which("sh") and shutil.which("git"), "sh oder git fehlt")
class Helper(unittest.TestCase):
    """Das Skript gegen ein echtes Repository."""
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        self.runs, self.repo = self.d / "runs", self.d / "repo"
        self.runs.mkdir()
        self.sh = self.d / "tinyops-branch"
        self.sh.write_text(agent_scripts.HELPERS["tinyops-branch"], encoding="utf-8")
        self.env = dict(os.environ, TINYOPS_RUN_DIR=str(self.runs), TINYOPS_RUN_ID="5", GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@x",
                        GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@x", LC_ALL="C.UTF-8")
        self.git("init", "-q", "-b", "main", str(self.repo), cwd=self.d)
        (self.repo / "a.txt").write_text("1\n")
        self.git("add", "-A")
        self.git("commit", "-qm", "start")

    def git(self, *a, cwd=None):
        return subprocess.run(["git", *a], cwd=str(cwd or self.repo), env=self.env, capture_output=True, text=True, check=True).stdout

    def run_(self, *a):
        return subprocess.run(["sh", str(self.sh), *a], cwd=str(self.repo), env=self.env, capture_output=True, text=True)

    def created(self):
        return bm.parse_created((self.runs / "5.branch").read_text(encoding="utf-8") if (self.runs / "5.branch").exists() else "")

    def branches(self):
        return sorted(self.git("for-each-ref", "--format=%(refname:short)", "refs/heads").split())

    def test_create_without_switch(self):
        head = self.git("rev-parse", "HEAD").strip()
        r = self.run_("anlegen", "T-1-5-ui", 'UI "getrennt"\nweil gross')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.branches(), ["agent/T-1-5-ui", "main"])
        self.assertEqual(self.git("symbolic-ref", "--short", "HEAD").strip(), "main", "bleibt, wo er war")
        c = self.created()[0]
        self.assertEqual((c["branch"], c["sha"], c["from"], c["switched"], c["reason"]), ("agent/T-1-5-ui", head, "main", False, 'UI "getrennt" weil gross'))
        r = self.run_("anlegen", "agent/T-1-5-ui")
        self.assertEqual(r.returncode, 2, "gibt es schon: nicht überschreiben")
        self.assertIn("gibt es schon", r.stderr)
        self.assertEqual(len(self.created()), 1)

    def test_switch_only_from_agent_branch(self):
        r = self.run_("anlegen", "--wechseln", "x")
        self.assertEqual(r.returncode, 2, "von main aus nicht wechseln")
        self.assertEqual(self.branches(), ["main"])
        self.git("switch", "-q", "-c", "agent/T-1-5")
        (self.repo / "a.txt").write_text("2\n")                # offene Änderung wandert mit, nichts geht verloren
        r = self.run_("anlegen", "T-1-5-b", "--wechseln", "Teil B")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.git("symbolic-ref", "--short", "HEAD").strip(), "agent/T-1-5-b")
        self.assertEqual((self.repo / "a.txt").read_text(), "2\n")
        c = self.created()[0]
        self.assertEqual((c["branch"], c["from"], c["switched"], c["reason"]), ("agent/T-1-5-b", "agent/T-1-5", True, "Teil B"))

    def test_same_rule_as_domain(self):
        """Review vom 21.12.: Skript und Fachregel entscheiden gleich, weil die Regel aus branchmap ins Skript kommt."""
        self.assertNotIn("@@", agent_scripts.HELPERS["tinyops-branch"].replace("@@BRANCH", ""))
        ok = []
        for name in GOOD + BAD:
            if not name:
                continue
            full = name if name.startswith("agent/") else "agent/" + name          # das Skript setzt agent/ davor
            r = self.run_("anlegen", name)
            self.assertEqual(r.returncode == 0, bm.agent_branch_ok(full), (name, r.stderr))
            ok += [full] if r.returncode == 0 else []
        self.assertEqual(self.branches(), sorted(ok + ["main"]))
        self.assertEqual(sorted(c["branch"] for c in self.created()), sorted(ok))
        self.assertTrue(set(GOOD) <= set(ok))

    def test_unregistered_is_partial_success(self):
        """Review vom 21.12.: Lässt sich der Eintrag nicht schreiben, steht der Branch trotzdem; Exit 4 sagt das, statt Erfolg zu melden."""
        (self.runs / "5.branch").mkdir()
        self.git("switch", "-q", "-c", "agent/T-1-5")
        r = self.run_("anlegen", "--wechseln", "b")
        self.assertEqual(r.returncode, 4, r.stderr)
        self.assertIn("angelegt und ausgecheckt, aber nicht bei tinyops eingetragen", r.stderr)
        self.assertIn("Nicht erneut anlegen", r.stderr)
        self.assertEqual(self.git("symbolic-ref", "--short", "HEAD").strip(), "agent/b")
        r = self.run_("anlegen", "c")
        self.assertEqual(r.returncode, 4)
        self.assertIn("ist angelegt, aber nicht", r.stderr)

    def test_from_is_any_git_name(self):
        """Review vom 21.12.: ein Herkunftsbranch mit +, den git angenommen hat, verwirft den Eintrag nicht."""
        self.git("switch", "-q", "-c", "agent/existing+suffix")
        r = self.run_("anlegen", "--wechseln", "new-one")
        self.assertEqual(r.returncode, 0, r.stderr)
        c = self.created()[0]
        self.assertEqual((c["branch"], c["from"], c["switched"]), ("agent/new-one", "agent/existing+suffix", True))
        self.assertEqual(bm.parse_created(made(**{"from": "a\u0001b"})), [], "Steuerzeichen bleiben draussen")

    def hook(self, code):
        h = self.repo / ".git" / "hooks" / "post-checkout"
        h.write_text("#!/bin/sh\nexit %d\n" % code)
        h.chmod(0o755)

    def test_hook_fails_after_checkout(self):
        """Review vom 21.12.: Ein fehlschlagender post-checkout-Hook nach dem Wechsel: eingetragen, wie es steht, als Teilerfolg (Exit 4)."""
        self.git("switch", "-q", "-c", "agent/T-1-5")
        self.hook(1)
        r = self.run_("anlegen", "--wechseln", "b")
        self.assertEqual(r.returncode, 4, r.stderr)
        self.assertIn("angelegt und ausgecheckt und eingetragen; git meldete trotzdem Exit 1", r.stderr)
        self.assertEqual(self.git("symbolic-ref", "--short", "HEAD").strip(), "agent/b")
        c = self.created()[0]
        self.assertEqual((c["branch"], c["switched"], c["sha"]), ("agent/b", True, self.git("rev-parse", "agent/b").strip()))

    def test_git_fails_nothing_made(self):
        """Ein sicherer Fehlschlag (Ref gesperrt): nichts angelegt, nichts eingetragen, Exit 1."""
        lock = self.repo / ".git" / "refs" / "heads" / "agent"
        lock.mkdir(parents=True)
        (lock / "x.lock").write_text("")
        r = self.run_("anlegen", "x")
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertIn("es ist nichts angelegt", r.stderr)
        self.assertEqual(self.branches(), ["main"])
        self.assertEqual(self.created(), [])

    def test_bad_names(self):
        for bad in ("", "../main", "a..b", "a//b", "a/", "a.lock", ".x", "a b", "a:b", "a~1", "a^", "a\\b", "x" * 300, "agent/"):
            r = self.run_("anlegen", bad) if bad else self.run_("anlegen")
            self.assertEqual(r.returncode, 2, bad)
        self.assertEqual(self.branches(), ["main"])
        self.assertFalse((self.runs / "5.branch").exists())

    def test_without_commit(self):
        empty = self.d / "leer"
        self.git("init", "-q", "-b", "main", str(empty), cwd=self.d)
        r = subprocess.run(["sh", str(self.sh), "anlegen", "x"], cwd=str(empty), env=self.env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)
        self.assertIn("noch kein Commit", r.stderr)

    def test_proposal_still_works(self):
        self.git("switch", "-q", "-c", "agent/T-1-5")
        self.run_("anlegen", "--wechseln", "T-1-5-b")
        (self.repo / "a.txt").write_text("3\n")
        self.git("commit", "-qam", "AK2")
        self.assertEqual(self.run_("übernehmen", "AK2 fertig").returncode, 0)
        text = (self.runs / "5.branch").read_text(encoding="utf-8")
        self.assertEqual(bm.parse_proposal(text)["branch"], "agent/T-1-5-b")
        self.assertEqual([c["branch"] for c in bm.parse_created(text)], ["agent/T-1-5-b"])


class View(unittest.TestCase):
    def test_switch_is_history(self):
        """Review vom 21.12.: «switched» beschreibt das Anlegen, nicht den heutigen Stand des Worktrees."""
        js = (ROOT / "static" / "js" / "branchmap.js").read_text(encoding="utf-8")
        self.assertIn("beim Anlegen darauf gewechselt", js)
        self.assertNotIn("Lauf steht darauf", js)


class InApp(unittest.TestCase):
    def setUp(self):
        base = Path(tempfile.mkdtemp())
        c = server.load_config(None)
        c.update(data_dir=str(base / "data"), connections=[],
                 agents=[{"id": "dev", "name": "Dev", "kind": "custom", "connection": "local", "workspace_root": "/tmp", "cloud": False,
                          "command": "true {prompt_file}"}])
        self.app = server.App(c, False, {}, base / "config.json", watchdog=False)

    def test_collect(self):
        st = self.app.store
        rid = st.agent_run_add("dev", "T-1", 1, "feature/T-1", "Link")
        out = "agent/T-1-%d" % rid
        st.agent_run_update(rid, status="fertig", phase="develop", started=time.time(), finished=time.time(), out_branch=out, mode="worktree")
        rd = self.app.agents.run_dir
        rd.mkdir(parents=True, exist_ok=True)
        (rd / ("%d.branch" % rid)).write_text(made(created=out + "-ui", **{"from": out}) + "\n" + prop(branch=out) + "\n")
        self.assertTrue(self.app.agents.collect(st.agent_run(rid)))
        r = st.agent_run(rid)
        self.assertEqual([c["branch"] for c in bm.created_of(r)], [out + "-ui"])
        self.assertEqual(self.app.agents.run_view(r)["adopt"]["reason"], "AK1 erfüllt")
        ab = bm.build("T-1", None, [r], [], [])["repos"][0]["agent_branches"]
        self.assertEqual([a["branch"] for a in ab], [out, out + "-ui"])
        (rd / ("%d.branch" % rid)).write_text("")
        self.assertTrue(self.app.agents.collect(st.agent_run(rid)))
        self.assertEqual(len(bm.created_of(st.agent_run(rid))), 1, "eine leere Datei löscht den Stand nicht")


if __name__ == "__main__":
    unittest.main()
