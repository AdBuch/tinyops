"""2026.50.2: Universum als Worktree des Aggregators, Repos nur auf Wunsch, bearbeiten und erweitern. Mit echtem git."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import universe  # noqa: E402
from test_v49 import _git, _repo, make_ws  # noqa: E402


class DefaultPicks(unittest.TestCase):
    """Reine Regel: was der Dialog vorwählt."""
    def rows(self):
        bs = lambda *n: [{"name": x, "local": True, "remote": False, "date": 10} for x in n]       # noqa: E731
        return [{"name": "a", "exists": True, "branches": bs("develop", "feature/T-1")}, {"name": "b", "exists": True, "branches": bs("develop")},
                {"name": "c", "exists": False, "branches": []}]

    def test_without_template_nothing_loaded(self):
        r = self.rows()
        universe.default_picks(r, "T-1", "*{key}*")
        self.assertEqual([x["pick"] for x in r], [{"kind": "release"}] * 3)
        self.assertEqual([x["suggest"] for x in r], ["feature/T-1", "", ""])

    def test_template_with_load(self):
        r = self.rows()
        universe.default_picks(r, "T-1", "*{key}*", {"load": ["a", "b", "c"]})
        self.assertEqual([x["pick"] for x in r], [{"kind": "branch", "ref": "feature/T-1"}, {"kind": "checkout"}, {"kind": "release"}])

    def test_old_template_without_load_keeps_old_meaning(self):
        r = self.rows()
        universe.default_picks(r, "T-1", "*{key}*", {"drop": ["b"]})
        self.assertEqual([x["pick"]["kind"] for x in r], ["branch", "release", "checkout"])

    def test_source_always_loaded(self):
        r = self.rows()
        universe.default_picks(r, "T-1", "*{key}*", None, "b", "mr")
        self.assertEqual(r[1]["pick"], {"kind": "mr"})


class Worktree(unittest.TestCase):
    def setUp(self):
        import server
        self.tmp = tempfile.TemporaryDirectory()
        self.w, self.agg = make_ws(self.tmp.name)
        for r in ("shop-core", "shop-web", "shop-mail"):
            _repo(self.w / r)
        (self.agg / ".gitignore").write_text(".idea/workspace.xml\n")
        _repo(self.agg)                                                  # der Aggregator ist ein eigenes Git-Repo
        _git(self.w / "shop-web", "branch", "feature/SHOP-7")
        _git(self.w / "shop-core", "branch", "feature/SHOP-7-core")
        self.cfgp = Path(self.tmp.name) / "config.json"
        self.cfgp.write_text(json.dumps({"workspaces": {"roots": [str(self.w)]}, "data_dir": str(Path(self.tmp.name) / "data")}))
        self.app = server.App(server.load_config(str(self.cfgp)), False, {}, self.cfgp, watchdog=False)
        self.app._launch_ide = lambda path: (False, "kein IntelliJ im Test")

    def tearDown(self):
        self.tmp.cleanup()

    def q(self, **kw):
        return lambda k, d="": kw.get(k, d)

    def create(self, repos, **kw):
        b = {"name": "shop-7", "key": "SHOP-7", "template": str(self.agg), "configs": ["Backend"], "profiles": [], "compose": [], "repos": repos}
        b.update(kw)
        return self.app.universe_create(b)

    def test_aggregator_becomes_worktree_with_links_bent(self):
        self.assertTrue(self.app.universe_prepare(self.q(key="SHOP-7"))["git"])
        u = self.create({"shop-web": {"kind": "branch", "ref": "feature/SHOP-7"}})
        ud = Path(u["path"])
        self.assertEqual(u["mode"], "worktree")
        self.assertTrue((ud / ".git").is_file())                                     # ein echter Worktree des Aggregators
        self.assertIn(str(ud), _git(self.agg, "worktree", "list"))
        self.assertEqual(universe.modules_of((ud / "pom.xml").read_text()), ["../shop-web-u-shop-7"])   # nur das geladene Repo
        self.assertEqual(u["repos"]["shop-core"], "nicht geladen (Release aus Maven)")
        cfgs = sorted(p.name for p in (ud / ".idea" / "runConfigurations").glob("*.xml"))
        self.assertNotIn("Frontend.xml", cfgs)                                       # nicht gewählte Run-Configs fallen weg
        self.assertIn('"$PROJECT_DIR$/../../shop-core/x"', (ud / ".idea" / "misc.xml").read_text())   # Pfade zeigen vom Worktree aus richtig
        self.assertEqual(_git(ud, "status", "--porcelain", "--untracked-files=no"), "")   # umgebogene Dateien zählen nicht als deine Änderung
        self.assertEqual(_git(self.agg, "status", "--porcelain"), "")                # dein Aggregator bleibt unberührt
        self.assertTrue((ud / "universe.env").is_file())

    def test_edit_adds_repo_in_same_folder_and_slot(self):
        u = self.create({"shop-web": {"kind": "branch", "ref": "feature/SHOP-7"}})
        p = self.app.universe_prepare(self.q(edit="shop-7"))
        rows = {r["name"]: r["pick"] for r in p["repos"]}
        self.assertEqual(rows["shop-web"], {"kind": "branch", "ref": "feature/SHOP-7"})          # weitermachen, wo du warst
        self.assertEqual(rows["shop-core"], {"kind": "release"})
        self.assertEqual(p["edit"]["sel"]["configs"], ["Backend"])
        rows["shop-core"] = {"kind": "branch", "ref": "feature/SHOP-7-core"}
        rows["shop-mail"] = {"kind": "checkout"}
        u2 = self.app.universe_update({"name": "shop-7", "template": str(self.agg), "configs": ["Backend", "Frontend"], "profiles": [], "compose": [],
                                       "repos": rows})
        self.assertEqual((u2["path"], u2["slot"]), (u["path"], u["slot"]))
        ud = Path(u2["path"])
        self.assertEqual(universe.modules_of((ud / "pom.xml").read_text()), ["../shop-core-u-shop-7", "../shop-web-u-shop-7", "../../shop-mail"])
        front = list((ud / ".idea" / "runConfigurations").glob("*Frontend*.xml"))
        self.assertEqual(len(front), 1)
        self.assertEqual(len(self.app.store.uni_all()), 1)
        self.assertEqual(len(u2["made"]), 2)                                         # beide eigenen Worktrees gemerkt
        # wieder herausnehmen: Frontend weg, versionierte Datei zurück auf den Stand des Aggregators
        u3 = self.app.universe_update({"name": "shop-7", "configs": ["Backend"], "repos": rows})
        self.assertEqual(_git(ud, "status", "--porcelain", "--untracked-files=no"), "")
        self.assertFalse(front[0].exists())
        self.assertNotIn(str(front[0].relative_to(ud)), u3["written"])

    def test_remove_cleans_worktrees_and_guards_own_changes(self):
        u = self.create({"shop-web": {"kind": "branch", "ref": "feature/SHOP-7"}})
        ud, web_wt = Path(u["path"]), self.w / ".tinyops-wt" / "shop-web-u-shop-7"
        (ud / "README.md").write_text("von Hand geändert")                         # eine echte Änderung im Aggregator-Worktree
        _git(ud, "add", "-N", "README.md")
        with self.assertRaises(Exception) as cm:
            self.app.universe_action("remove", {"name": "shop-7"})
        self.assertTrue(getattr(cm.exception, "data", {}).get("force"))
        self.assertTrue(ud.exists())
        r = self.app.universe_action("remove", {"name": "shop-7", "force": True})
        self.assertFalse(ud.exists())
        self.assertFalse(web_wt.exists())
        self.assertEqual(r["kept"], [])
        self.assertNotIn(str(ud), _git(self.agg, "worktree", "list"))
        self.assertIn("feature/SHOP-7", _git(self.w / "shop-web", "branch", "--list", "feature/SHOP-7"))     # Branches bleiben

    def test_failure_leaves_nothing_behind(self):
        """Rückmeldung vom 09.12.: nach einem Fehler beim Anlegen liess sich ein zweiter Versuch nicht öffnen. Jetzt: ganz oder gar nicht."""
        import universe as U
        real = U.write
        U.write = lambda *a, **k: (_ for _ in ()).throw(OSError("Platte voll"))
        try:
            with self.assertRaises(OSError):
                self.create({"shop-web": {"kind": "branch", "ref": "feature/SHOP-7"}})
        finally:
            U.write = real
        self.assertFalse((self.w / ".tinyops-wt" / "u-shop-7").exists())
        self.assertFalse((self.w / ".tinyops-wt" / "shop-web-u-shop-7").exists())
        self.assertEqual(self.app.store.uni_all(), [])
        self.assertNotIn("u-shop-7", _git(self.agg, "worktree", "list"))
        u = self.create({"shop-web": {"kind": "branch", "ref": "feature/SHOP-7"}})     # derselbe Name geht danach
        self.assertTrue((Path(u["path"]) / ".git").is_file())

    def test_without_git_aggregator_copy_as_before(self):
        import shutil
        shutil.rmtree(self.agg / ".git")
        self.assertFalse(self.app.universe_prepare(self.q(key="SHOP-7"))["git"])
        u = self.create({"shop-web": {"kind": "checkout"}})
        self.assertEqual(u["mode"], "kopie")
        self.assertFalse((Path(u["path"]) / ".git").exists())

    def test_old_universe_can_be_edited(self):
        """Ein Universum aus 0.49 (ohne gespeicherte Auswahl) lässt sich trotzdem bearbeiten."""
        self.app.store.uni_set("alt", {"path": str(self.w / ".tinyops-wt" / "u-alt"), "slot": 5, "key": "SHOP-1", "template": str(self.agg),
                                       "repos": {"shop-core": "dein Checkout", "shop-web": "Release (Maven)", "shop-mail": "bugfix/x"},
                                       "swap": {"shop-mail": "/x"}, "configs": ["Backend"]})
        e = self.app._uni_edit_of("alt")
        self.assertEqual(e["picks"], {"shop-core": {"kind": "checkout"}, "shop-web": {"kind": "release"}, "shop-mail": {"kind": "branch", "ref": "bugfix/x"}})
        self.assertEqual(e["sel"]["configs"], ["Backend"])

    def test_template_saves_which_repos_load(self):
        self.app.universe_variants({"variants": [{"name": "Web", "template": str(self.agg), "configs": ["Backend"], "load": ["shop-web"]},
                                                 {"name": "Alt", "template": str(self.agg), "configs": [], "drop": ["shop-mail"]}]})
        vs = {v["name"]: v for v in self.app.universes()["variants"]}
        self.assertEqual(vs["Web"]["load"], ["shop-web"])
        self.assertNotIn("load", vs["Alt"])                                         # alte Vorlagen behalten ihre Bedeutung
        rows = {r["name"]: r["pick"] for r in self.app.universe_prepare(self.q(key="SHOP-7", variant=vs["Web"]["id"]))["repos"]}
        self.assertEqual(rows, {"shop-core": {"kind": "release"}, "shop-web": {"kind": "branch", "ref": "feature/SHOP-7"}, "shop-mail": {"kind": "release"}})


if __name__ == "__main__":
    unittest.main()
