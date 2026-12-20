"""2026.51.11 (Endspurt A, dritter Teil): Das Universum zieht nach jedem Entwickeln-Lauf nach.
Regeln (unifollow) ohne App; das Holen und Auschecken (area_universe) mit echtem git."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import unifollow  # noqa: E402
from test_v49 import _git, _repo  # noqa: E402


def uni(name="t-1", key="T-1", **repos):
    """Universum mit Repos aus Läufen: repos = {Repo: Lauf-Nr}."""
    return {"name": name, "key": key, "swap": {r: "/w/.tinyops-wt/%s-run%d" % (r, n) for r, n in repos.items()},
            "picks": {r: {"kind": "run"} for r in repos}, "runs": dict(repos), "repos": {r: "Lauf %d" % n for r, n in repos.items()}}


def run(i, repo="core", status="fertig", phase="develop", ticket="T-1"):
    return {"id": i, "status": status, "phase": phase, "ticket": ticket, "project_id": repo}


class Rules(unittest.TestCase):
    def due(self, unis, runs, state=None, now=10_000):
        by = {}
        for r in runs:
            by.setdefault(r["ticket"], []).append(r)
        return unifollow.due(unis, lambda k: by.get(k, []), lambda r: r["project_id"], state or {}, now)

    def test_run_repos_only_from_a_run(self):
        u = uni(core=5)
        u["swap"]["web"] = "/w/web-branch"
        u["picks"]["web"] = {"kind": "branch", "ref": "feature/T-1"}
        u["swap"]["mail"] = "/w/mail-mr"
        u["picks"]["mail"] = {"kind": "mr"}
        self.assertEqual(unifollow.run_repos(u), {"core": 5})

    def test_older_universe_reads_the_label(self):
        u = uni(core=5)
        del u["runs"]
        self.assertEqual(unifollow.run_repos(u), {"core": 5})
        u["repos"]["core"] = "irgendwas"
        self.assertEqual(unifollow.run_repos(u), {})

    def test_newest_finished_develop_run_of_same_task_and_repo(self):
        runs = [run(5), run(6, status="fehlgeschlagen"), run(7), run(8, phase="review"), run(9, repo="web"), run(10, ticket="T-2")]
        self.assertEqual(self.due([uni(core=5)], runs), [{"universe": "t-1", "repo": "core", "path": "/w/.tinyops-wt/core-run5", "from": 5, "run": 7}])

    def test_nothing_newer_nothing_due(self):
        self.assertEqual(self.due([uni(core=7)], [run(5), run(7)]), [])
        self.assertEqual(self.due([dict(uni(core=5), key="")], [run(7)]), [])

    def test_waits_while_a_develop_run_works(self):
        self.assertEqual(self.due([uni(core=5)], [run(7), run(8, status="läuft")]), [])
        self.assertEqual(self.due([uni(core=5)], [run(7), run(8, status="läuft", phase="review")])[0]["run"], 7)

    def test_two_repos_each_on_its_own(self):
        d = self.due([uni(core=5, web=6)], [run(7), run(8, repo="web")])
        self.assertEqual([(x["repo"], x["run"]) for x in d], [("core", 7), ("web", 8)])

    def test_retry_after_an_hour_at_most_three_times(self):
        it = {"universe": "t-1", "repo": "core", "path": "/p", "from": 5, "run": 7}
        st = unifollow.record({}, it, {"state": "fehler", "why": "SSH weg"}, 10_000)
        self.assertEqual(self.due([uni(core=5)], [run(7)], st, now=10_100), [])
        self.assertEqual(len(self.due([uni(core=5)], [run(7)], st, now=10_000 + unifollow.RETRY_S)), 1)
        st = unifollow.record(st, it, {"state": "fehler"}, 20_000)
        st = unifollow.record(st, it, {"state": "fehler"}, 30_000)
        self.assertEqual(st["t-1"]["core"]["tries"], 3)
        self.assertEqual(self.due([uni(core=5)], [run(7)], st, now=99_999), [])
        self.assertTrue(unifollow.view(st, "t-1")[0]["gave_up"])
        self.assertEqual(len(self.due([uni(core=5)], [run(7), run(11)], st, now=99_999)), 1)      # ein neuer Lauf versucht es wieder

    def test_kept_worktree_is_settled_until_the_next_run(self):
        it = {"universe": "t-1", "repo": "core", "path": "/p", "from": 5, "run": 7}
        st = unifollow.record({}, it, {"state": "bleibt", "why": "2 geänderte Dateien"}, 10_000)
        self.assertEqual(self.due([uni(core=5)], [run(7)], st, now=10_000 + 10 * unifollow.RETRY_S), [])
        self.assertFalse(unifollow.view(st, "t-1")[0]["gave_up"])
        self.assertEqual(self.due([uni(core=5)], [run(7), run(8)], st)[0]["run"], 8)

    def test_apply_moves_label_only_on_success(self):
        u = dict(uni(core=5), created=1)
        it = {"universe": "t-1", "repo": "core", "path": "/p", "from": 5, "run": 7}
        self.assertIsNone(unifollow.apply(u, it, {"state": "bleibt"}))
        self.assertIsNone(unifollow.apply(u, it, {"state": "fehler"}))
        d = unifollow.apply(u, it, {"state": "nachgezogen", "sha": "ab" * 20})
        self.assertEqual((d["runs"]["core"], d["repos"]["core"]), (7, "Lauf 7"))
        self.assertNotIn("name", d)
        self.assertNotIn("created", d)
        self.assertEqual(u["runs"]["core"], 5)                                       # das Original bleibt unverändert

    def test_forget_and_bad_state(self):
        self.assertEqual(unifollow.forget({"a": {}, "b": {}}, ["b"]), {"b": {}})
        self.assertEqual(unifollow.load("kaputt"), {})
        self.assertEqual(unifollow.load("[1]"), {})


class Pull(unittest.TestCase):
    """Adapter mit echtem git: Checkout, Worktree des Universums aus Lauf 5, ein Agenten-Repo mit dem Branch von Lauf 7."""
    def setUp(self):
        import server
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.clone = base / "work" / "shop-core"
        self.clone.mkdir(parents=True)
        (self.clone / "a.txt").write_text("1\n")
        _repo(self.clone)
        self.agent = base / "agent" / "shop-core"
        self.agent.parent.mkdir()
        _git(self.agent.parent, "clone", "-q", str(self.clone), str(self.agent))
        _git(self.agent, "config", "user.name", "Agent")
        _git(self.agent, "config", "user.email", "agent@example.invalid")
        _git(self.agent, "checkout", "-qb", "agent/T-1-7")
        (self.agent / "a.txt").write_text("2\n")
        _git(self.agent, "commit", "-qam", "AK1: neu")
        self.new = _git(self.agent, "rev-parse", "HEAD")
        self.old = _git(self.clone, "rev-parse", "HEAD")
        self.wt = base / "work" / ".tinyops-wt" / "shop-core-run5"
        _git(self.clone, "worktree", "add", "-q", "--detach", str(self.wt), self.old)
        cfgp = base / "config.json"
        cfgp.write_text(json.dumps({"data_dir": str(base / "data")}))
        self.app = server.App(server.load_config(str(cfgp)), False, {}, cfgp, watchdog=False)
        self.app.agents = object()                                         # nur: Agenten sind eingerichtet
        self.runs = {5: run(5, repo=1), 7: dict(run(7, repo=1), out_branch="agent/T-1-7", mode="worktree")}
        self.app.store.agent_runs = lambda ticket=None, **kw: [r for r in self.runs.values() if r["ticket"] == ticket]
        self.app.store.agent_run = lambda rid: self.runs.get(int(rid))
        self.app._repo_of = lambda host, pid: str(self.clone) if pid == 1 else ""
        self.app._run_src = lambda r: (r.get("out_branch") or "", str(self.agent), None, True)
        self.app.store.uni_set("shop-t1", {"key": "T-1", "path": str(base / "u"), "swap": {"shop-core": str(self.wt)},
                                            "picks": {"shop-core": {"kind": "run"}}, "runs": {"shop-core": 5}, "repos": {"shop-core": "Lauf 5"}})

    def tearDown(self):
        self.tmp.cleanup()

    def u(self):
        return next(x for x in self.app.store.uni_all() if x["name"] == "shop-t1")

    def follow(self):
        return next(x for x in self.app.universes(full=False)["items"] if x["name"] == "shop-t1")["follow"]

    def test_pulls_the_new_run_into_the_same_worktree(self):
        self.assertEqual(len(self.app.universe_follow_tick()), 1)
        self.assertEqual(_git(self.wt, "rev-parse", "HEAD"), self.new)
        self.assertEqual((self.wt / "a.txt").read_text(), "2\n")
        self.assertEqual(_git(self.clone, "rev-parse", "--abbrev-ref", "HEAD"), "develop")                # kein Branch verschoben
        self.assertEqual(_git(self.clone, "rev-parse", "develop"), self.old)
        self.assertEqual((self.u()["runs"]["shop-core"], self.u()["repos"]["shop-core"]), (7, "Lauf 7"))
        f = self.follow()
        self.assertEqual((f[0]["state"], f[0]["run"], f[0]["sha"]), ("nachgezogen", 7, self.new))
        self.assertEqual(self.app.universe_follow_tick(), [])                                             # erledigt
        self.assertEqual(len(self.app.audit_log.rows(action="universe.follow")), 1)

    def test_changed_worktree_stays(self):
        (self.wt / "a.txt").write_text("von Hand\n")
        self.app.universe_follow_tick()
        self.assertEqual(_git(self.wt, "rev-parse", "HEAD"), self.old)
        self.assertEqual((self.wt / "a.txt").read_text(), "von Hand\n")
        self.assertEqual(self.u()["repos"]["shop-core"], "Lauf 5")
        f = self.follow()[0]
        self.assertEqual(f["state"], "bleibt")
        self.assertIn("geänderte Dateien", f["why"])
        self.assertEqual(self.app.universe_follow_tick(), [])                                             # kein neuer Versuch

    def test_foreign_folder_is_not_touched(self):
        other = Path(self.tmp.name) / "fremd"
        other.mkdir()
        (other / "a.txt").write_text("x\n")
        _repo(other)
        head = _git(other, "rev-parse", "HEAD")
        d = self.u()
        d["swap"]["shop-core"] = str(other)
        self.app.store.uni_set("shop-t1", {k: v for k, v in d.items() if k not in ("name", "created")})
        self.app.universe_follow_tick()
        self.assertEqual(_git(other, "rev-parse", "HEAD"), head)
        self.assertEqual(self.follow()[0]["state"], "bleibt")

    def test_your_checkout_itself_is_not_touched(self):
        d = self.u()
        d["swap"]["shop-core"] = str(self.clone)
        self.app.store.uni_set("shop-t1", {k: v for k, v in d.items() if k not in ("name", "created")})
        self.app.universe_follow_tick()
        self.assertEqual(_git(self.clone, "rev-parse", "HEAD"), self.old)
        self.assertEqual(self.follow()[0]["state"], "bleibt")

    def set_path(self, path):
        d = self.u()
        d["swap"]["shop-core"] = str(path)
        self.app.store.uni_set("shop-t1", {k: v for k, v in d.items() if k not in ("name", "created")})

    def test_subfolder_of_your_checkout_is_not_touched(self):
        """Review vom 20.12.: ein Unterordner des Checkouts (auch über einen Symlink) teilt das Git-Verzeichnis, ist aber kein Worktree."""
        (self.clone / "sub").mkdir()
        (self.clone / "sub" / "x.txt").write_text("x\n")
        _git(self.clone, "add", "-A")
        _git(self.clone, "commit", "-qm", "sub")
        head = _git(self.clone, "rev-parse", "HEAD")
        link = Path(self.tmp.name) / "link"
        link.symlink_to(self.clone / "sub")
        for p in (self.clone / "sub", link):
            self.set_path(p)
            self.app.store.kv_set(unifollow.KV, "{}")
            self.app.universe_follow_tick()
            self.assertEqual(_git(self.clone, "rev-parse", "HEAD"), head)
            self.assertEqual(_git(self.clone, "rev-parse", "--abbrev-ref", "HEAD"), "develop")
            self.assertEqual(self.follow()[0]["state"], "bleibt")

    def test_subfolder_of_the_worktree_is_not_touched(self):
        (self.wt / "sub").mkdir()
        self.set_path(self.wt / "sub")
        self.app.universe_follow_tick()
        self.assertEqual(_git(self.wt, "rev-parse", "HEAD"), self.old)
        self.assertEqual(self.follow()[0]["state"], "bleibt")

    def test_ignored_local_file_is_not_overwritten(self):
        """Review vom 20.12.: eine ignorierte lokale Datei, die der Agent versioniert, bricht das Nachziehen ab statt sie zu ersetzen."""
        (self.agent / "private.txt").write_text("vom Agenten\n")
        _git(self.agent, "add", "private.txt")
        _git(self.agent, "commit", "-qm", "AK1: private")
        excl = Path(_git(self.wt, "rev-parse", "--git-path", "info/exclude"))
        excl = excl if excl.is_absolute() else self.wt / excl
        excl.parent.mkdir(parents=True, exist_ok=True)
        excl.write_text("private.txt\n")
        (self.wt / "private.txt").write_text("meins\n")
        self.app.universe_follow_tick()
        self.assertEqual((self.wt / "private.txt").read_text(), "meins\n")
        self.assertEqual(_git(self.wt, "rev-parse", "HEAD"), self.old)
        self.assertEqual(self.follow()[0]["state"], "fehler")

    def test_branch_or_checkout_source_is_never_followed(self):
        d = self.u()
        d["picks"]["shop-core"] = {"kind": "branch", "ref": "develop"}
        self.app.store.uni_set("shop-t1", {k: v for k, v in d.items() if k not in ("name", "created")})
        self.assertEqual(self.app.universe_follow_tick(), [])
        self.assertEqual(_git(self.wt, "rev-parse", "HEAD"), self.old)

    def test_fetch_error_retries_later(self):
        self.app._run_src = lambda r: ("agent/gibt-es-nicht", str(self.agent), None, True)
        self.app.universe_follow_tick()
        f = self.follow()[0]
        self.assertEqual((f["state"], f["tries"]), ("fehler", 1))
        self.assertIn("nicht geholt", f["why"])
        self.assertEqual(self.app.universe_follow_tick(), [])                                             # erst nach einer Stunde
        self.assertEqual(_git(self.wt, "rev-parse", "HEAD"), self.old)

    def test_removed_universe_is_forgotten(self):
        self.app._run_src = lambda r: ("agent/gibt-es-nicht", str(self.agent), None, True)
        self.app.universe_follow_tick()
        self.app.store.uni_delete("shop-t1")
        self.app.universe_follow_tick()
        self.assertEqual(json.loads(self.app.store.kv_get(unifollow.KV)), {})



class Create(unittest.TestCase):
    """Quelle «Lauf» im Dialog: das Universum merkt sich die Nummer (runs), auch nach «Bearbeiten»."""
    def setUp(self):
        import server
        from test_v49 import make_ws
        self.tmp = tempfile.TemporaryDirectory()
        self.w, self.agg = make_ws(self.tmp.name)
        for r in ("shop-core", "shop-web", "shop-mail"):
            _repo(self.w / r)
        _repo(self.agg)
        cfgp = Path(self.tmp.name) / "config.json"
        cfgp.write_text(json.dumps({"workspaces": {"roots": [str(self.w)]}, "data_dir": str(Path(self.tmp.name) / "data")}))
        self.app = server.App(server.load_config(str(cfgp)), False, {}, cfgp, watchdog=False)
        self.app._launch_ide = lambda path: (False, "kein IntelliJ im Test")
        self.wt = self.w / ".tinyops-wt" / "shop-core-run5"
        _git(self.w / "shop-core", "worktree", "add", "-q", "--detach", str(self.wt), "HEAD")
        self.app.run_checkout = lambda rid, launch=True: {"path": str(self.wt), "sha": "x", "launched": False, "hint": ""}
        self.app.store.agent_run = lambda rid: {"id": rid, "ticket": "SHOP-7", "project_id": 1}

    def tearDown(self):
        self.tmp.cleanup()

    def test_run_number_is_kept(self):
        u = self.app.universe_create({"name": "shop-7", "key": "SHOP-7", "template": str(self.agg), "configs": ["Backend"], "profiles": [],
                                      "compose": [], "repos": {"shop-core": {"kind": "run"}}, "source": {"kind": "run", "run": 5}})
        self.assertEqual(u["runs"], {"shop-core": 5})
        self.assertEqual(unifollow.run_repos(u), {"shop-core": 5})
        u2 = self.app.universe_update({"name": "shop-7", "configs": ["Backend"], "profiles": [], "compose": [],
                                       "repos": {"shop-core": {"kind": "run"}, "shop-web": {"kind": "checkout"}}, "open": False})
        self.assertEqual(u2["runs"], {"shop-core": 5})
        self.assertEqual(u2["swap"]["shop-core"], str(self.wt))

if __name__ == "__main__":
    unittest.main()
