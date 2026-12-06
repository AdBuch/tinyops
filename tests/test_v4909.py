"""2026.49.9: Branch aus dem Ticket – Name nach Muster, in den gewählten Repos, lokal vom Ziel-Branch, ohne Umschalten und ohne Push."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("TINYOPS_HOME", tempfile.mkdtemp())
import area_newbranch as nb  # noqa: E402
import routes  # noqa: E402
import server  # noqa: E402
import ui  # noqa: E402

ENV = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.org", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.org",
           GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_NOSYSTEM="1")


def git(cwd, *a):
    r = subprocess.run(["git", "-C", str(cwd)] + list(a), capture_output=True, text=True, env=ENV)
    if r.returncode:
        raise AssertionError("git %s: %s" % (" ".join(a), r.stderr))
    return r.stdout.strip()


def repo_with_origin(base, name):
    """origin (bare) mit main und develop; Klon steht auf main, develop auf origin ist einen Commit weiter als lokal."""
    seed, bare, clone = base / ("seed-" + name), base / ("origin-" + name + ".git"), base / name
    git(base, "init", "-q", "-b", "main", str(seed))
    (seed / "a.txt").write_text("1")
    git(seed, "add", ".")
    git(seed, "commit", "-qm", "eins")
    git(seed, "branch", "develop")
    git(base, "clone", "-q", "--bare", str(seed), str(bare))
    git(base, "clone", "-q", str(bare), str(clone))
    git(seed, "checkout", "-q", "develop")
    (seed / "a.txt").write_text("2")
    git(seed, "commit", "-qam", "zwei auf develop")
    git(seed, "push", "-q", str(bare), "develop")
    return clone, bare


class NewBranch(unittest.TestCase):
    def setUp(self):
        self.base = Path(tempfile.mkdtemp())
        self.core, self.core_origin = repo_with_origin(self.base, "core")
        self.web, _ = repo_with_origin(self.base, "web")
        self.other, _ = repo_with_origin(self.base, "other")
        c = server.load_config(None)
        c.update(data_dir=str(self.base / "data"), projects=[{"id": 1, "name": "core", "repo_path": str(self.core)},
                                                              {"id": 2, "name": "web", "repo_path": str(self.web)}])
        self.app = server.App(c, False, {}, self.base / "config.json", watchdog=False)
        self.q = lambda d: (lambda k: d.get(k))
        os.environ["GIT_CONFIG_GLOBAL"], os.environ["GIT_CONFIG_NOSYSTEM"] = "/dev/null", "1"
        self.addCleanup(os.environ.pop, "GIT_CONFIG_GLOBAL", None)
        self.addCleanup(os.environ.pop, "GIT_CONFIG_NOSYSTEM", None)

    def test_prepare_name_repos_target(self):
        p = self.app.branch_new_prepare(self.q({"key": "dlp-7", "src": '{"kind": "mr", "project_id": 2, "iid": 4}'}))
        self.assertEqual((p["key"], p["name"], p["pattern"]), ("DLP-7", "feature/DLP-7", "feature/{key}"))
        self.assertEqual([(r["name"], r["why"], r["pick"]) for r in p["repos"]], [("web", "mr", True), ("core", "projekt", False)])
        self.assertEqual(p["repos"][0]["target"], "main", "origin/HEAD zeigt auf main")
        self.assertIn("develop", p["repos"][0]["branches"])
        self.app.cfg["universes"] = {"new_branch_pattern": "bugfix/{key_lower}"}
        self.assertEqual(self.app.branch_new_prepare(self.q({"key": "DLP-7"}))["name"], "bugfix/dlp-7")
        with self.assertRaises(server.UserError):
            self.app.branch_new_prepare(self.q({"key": "kein key"}))

    def test_create_local_from_fresh_target_no_checkout_no_push(self):
        before = git(self.core, "rev-parse", "--abbrev-ref", "HEAD")
        out = self.app.branch_new({"key": "DLP-7", "name": "feature/DLP-7", "fetch": True,
                                   "repos": [{"path": str(self.core), "target": "develop"}, {"path": str(self.web), "target": "main"}]})
        self.assertEqual([(r["name"], r["state"], r["base"]) for r in out["results"]],
                         [("core", "angelegt", "origin/develop"), ("web", "angelegt", "origin/main")])
        self.assertEqual(git(self.core, "rev-parse", "feature/DLP-7"), git(self.core, "rev-parse", "origin/develop"), "vom abgeholten Stand")
        self.assertEqual(git(self.core, "log", "-1", "--format=%s", "feature/DLP-7"), "zwei auf develop")
        self.assertEqual(git(self.core, "rev-parse", "--abbrev-ref", "HEAD"), before, "dein Checkout bleibt, wo er ist")
        self.assertEqual(git(self.core_origin, "branch", "--list", "feature/*"), "", "nichts gepusht")
        self.assertEqual(subprocess.run(["git", "-C", str(self.core), "config", "--get", "branch.feature/DLP-7.remote"], env=ENV).returncode, 1,
                         "verfolgt nicht develop; der Push setzt den Upstream")
        self.assertIn(nb.push_cmd(str(self.core), "feature/DLP-7"), out["push"])
        a = [r for r in self.app.audit_log.export() if r["action"] == "branch.new"][-1]
        self.assertEqual((a["target"], a["detail"]["created"]), ("DLP-7", 2))
        again = self.app.branch_new({"key": "DLP-7", "name": "feature/DLP-7", "repos": [{"path": str(self.core), "target": "develop"}]})
        self.assertEqual(again["results"][0]["state"], "gibt es schon")

    def test_existing_on_origin_is_tracked(self):
        git(self.base / "seed-core", "branch", "feature/DLP-8", "main")
        git(self.base / "seed-core", "push", "-q", str(self.core_origin), "feature/DLP-8")
        git(self.core, "fetch", "-q", "origin")
        out = self.app.branch_new({"key": "DLP-8", "name": "feature/DLP-8", "fetch": False, "repos": [{"path": str(self.core), "target": "develop"}]})
        self.assertEqual(out["results"][0]["state"], "von origin übernommen")
        self.assertEqual(git(self.core, "rev-parse", "--abbrev-ref", "feature/DLP-8@{upstream}"), "origin/feature/DLP-8")

    def test_refuses(self):
        for name in ("main", "develop", "release/1.2", "-x", "", "HEAD"):
            with self.assertRaises(server.UserError, msg=name):
                self.app.branch_new({"key": "DLP-7", "name": name, "repos": [{"path": str(self.core), "target": "main"}]})
        with self.assertRaises(server.UserError) as e:
            self.app.branch_new({"key": "DLP-7", "name": "feature/DLP-7", "repos": [{"path": str(self.other), "target": "main"}]})
        self.assertIn("kein Repo aus der Liste", str(e.exception))
        with self.assertRaises(server.UserError):
            self.app.branch_new({"key": "DLP-7", "name": "feature/DLP-7", "repos": []})
        out = self.app.branch_new({"key": "DLP-7", "name": "feature/DLP-7", "fetch": False, "repos": [{"path": str(self.core), "target": "gibtsnicht"}]})
        self.assertEqual((out["results"][0]["ok"], out["results"][0]["state"]), (False, "Ziel-Branch gibtsnicht gibt es nicht"))
        out = self.app.branch_new({"key": "DLP-7", "name": "feature/a..b", "repos": [{"path": str(self.core), "target": "main"}]})
        self.assertEqual(out["results"][0]["state"], "Name ungültig")
        self.assertEqual(git(self.core, "branch", "--list", "feature/*"), "")

    def test_review_target_checked_before_fetch_and_push_quoted(self):
        """Review (Codex): ein Ziel wie «+develop:refs/heads/main» oder «--upload-pack=…» darf nie an git fetch gehen."""
        main_before = git(self.core, "rev-parse", "main")
        git(self.core, "checkout", "-q", "-b", "andere")
        for bad in ("+develop:refs/heads/main", "--upload-pack=touch /tmp/x", "develop;id", "-x"):
            out = self.app.branch_new({"key": "DLP-7", "name": "feature/DLP-7", "fetch": True, "repos": [{"path": str(self.core), "target": bad}]})
            self.assertEqual((out["results"][0]["ok"], out["results"][0]["state"]), (False, "Ziel-Branch ungültig"), bad)
        self.assertEqual(git(self.core, "rev-parse", "main"), main_before, "main nicht verschoben")
        self.assertEqual(git(self.core, "branch", "--list", "feature/*"), "")
        for bad in ("feature/DLP-7;echo${IFS}x", "feature/$(id)", "feature/a b"):
            with self.assertRaises(server.UserError, msg=bad):
                self.app.branch_new({"key": "DLP-7", "name": bad, "repos": [{"path": str(self.core), "target": "develop"}]})
        self.assertEqual(nb.push_cmd("/home/me/my repo", "feature/X"), "git -C '/home/me/my repo' push -u origin feature/X")

    def test_pattern_setting_saved(self):
        self.app.config_path.write_text("{}")
        r = self.app.universe_variants({"variants": [], "new_branch_pattern": "bugfix/{key}"})
        self.assertEqual(r["new_branch_pattern"], "bugfix/{key}")
        with self.assertRaises(server.UserError):
            self.app.universe_variants({"variants": [], "new_branch_pattern": "ohne key"})


class Wiring(unittest.TestCase):
    def test_routes_and_ui(self):
        self.assertIsNotNone(routes.find_route("GET", "/api/branch/new")[0])
        fn, _ = routes.find_route("POST", "/api/branch/new")
        self.assertIsNotNone(fn)
        self.assertIn('path.startswith("/api/branch/")', (ROOT / "routes.py").read_text(encoding="utf-8"), "von Geräten nicht schreibbar")
        js = ui.source(ROOT)
        for s in ("data-nbr", "/api/branch/new", "id=\"nbGo\"", "Push-Befehl kopieren", "uvNew"):
            self.assertIn(s, js)
        self.assertIn('id="nbDlg"', (ROOT / "static" / "index.html").read_text(encoding="utf-8"))

    def test_names(self):
        self.assertEqual(nb.new_name("feature/{key}", "DLP-1"), "feature/DLP-1")
        self.assertTrue(all(nb.protected(n) for n in ("main", "master", "develop", "release/x", "hotfix/y")))
        self.assertFalse(nb.protected("feature/DLP-1"))

    def test_demo(self):
        c = server.load_config(None)
        c.update(data_dir=tempfile.mkdtemp())
        app = server.App(c, True, {}, Path("/nonexistent/c.json"), watchdog=False)
        p = app.branch_new_prepare(lambda k: {"key": "DLP-1"}.get(k))
        self.assertTrue(p["demo"])
        out = app.branch_new({"key": "DLP-1", "name": p["name"], "repos": [{"path": p["repos"][0]["path"], "target": "develop"}]})
        self.assertTrue(out["demo"])


if __name__ == "__main__":
    unittest.main()
