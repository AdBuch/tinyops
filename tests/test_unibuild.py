"""Slot 3 (2026.52.2): Universum anlegen und bearbeiten in Schritten.

`Contract` hält den bestehenden Vertrag von universe_create/universe_update fest (vor dem Umbau gegen den alten Code geschrieben):
alte Eingabeform (0.49: Variante und Quelle) und neue (je Repo eine Auswahl), Repo-Quellen mit ihren Beschriftungen, Portblock,
Warnungen, geschriebene Dateien, gespeicherter Datensatz, Audit und das Zurücknehmen nach einem Fehler.
`Steps` prüft die Schritte in unibuild.py ohne App, mit Ersatzadaptern: Reihenfolge der Nebenwirkungen und welche Schritte
abgeschlossen waren, wenn einer fehlschlägt."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import universe  # noqa: E402
from common import UserError  # noqa: E402
from test_v49 import _git, _repo, make_ws  # noqa: E402

DATA_KEYS = {"path", "title", "variant", "variant_name", "slot", "key", "swap", "repos", "runs", "made", "configs", "ports", "compose",
             "warnings", "source", "up", "template", "mode", "sel", "picks", "written"}


class Contract(unittest.TestCase):
    def setUp(self):
        import server
        self.tmp = tempfile.TemporaryDirectory()
        self.w, self.agg = make_ws(self.tmp.name)
        for r in ("shop-core", "shop-web", "shop-mail"):
            _repo(self.w / r)
        _git(self.w / "shop-web", "branch", "feature/SHOP-7")
        self.cfgp = Path(self.tmp.name) / "config.json"
        self.cfgp.write_text(json.dumps({"workspaces": {"roots": [str(self.w)]}, "data_dir": str(Path(self.tmp.name) / "data")}))
        self.app = server.App(server.load_config(str(self.cfgp)), False, {}, self.cfgp, watchdog=False)
        self.launched = []
        self.app._launch_ide = lambda path: (self.launched.append(path), (False, "kein IntelliJ im Test"))[1]
        self.web = str((self.w / "shop-web").resolve())
        self.app._repo_of = lambda host, pid: self.web if int(pid) == 5 else ""
        self.opened, self.checked = [], []

        def ide_open(src, launch=True):
            self.opened.append((src, launch))
            return {"path": "/x/shop-web-mr41", "sha": "1a2b3c4d5e6f"}

        def run_checkout(run, launch=True):
            self.checked.append((run, launch))
            return {"path": "/x/shop-web-run7"}
        self.app.ide_open = ide_open
        self.app.run_checkout = run_checkout
        self.app.store.agent_run = lambda rid: {"id": rid, "ticket": "SHOP-9", "project_id": 5} if int(rid) == 7 else None

    def tearDown(self):
        self.tmp.cleanup()

    def audits(self):
        return [a for a in self.app.audit_log.rows(limit=50) if a["action"].startswith("universe.")]

    def detail(self, a):
        d = a.get("detail")
        return json.loads(d) if isinstance(d, str) else (d or {})

    def test_new_form_sources_labels_ports_files_record_audit(self):
        u = self.app.universe_create({"name": "Shop 7", "key": "SHOP-7", "template": str(self.agg), "configs": ["Backend"], "profiles": [],
                                      "compose": [], "repos": {"shop-web": {"kind": "branch", "ref": "feature/SHOP-7"},
                                                               "shop-core": {"kind": "checkout"}}})
        self.assertEqual(u["name"], "shop-7")
        self.assertEqual(u["repos"], {"shop-core": "dein Checkout", "shop-web": "feature/SHOP-7", "shop-mail": "nicht geladen (Release aus Maven)"})
        wt = self.w / ".tinyops-wt" / "shop-web-u-shop-7"
        self.assertEqual(list(u["swap"]), ["shop-web"])
        self.assertEqual(Path(u["swap"]["shop-web"]).resolve(), wt.resolve())
        self.assertEqual(u["made"], [[self.web, u["swap"]["shop-web"]]])
        self.assertEqual(u["picks"], {"shop-core": {"kind": "checkout"}, "shop-web": {"kind": "branch", "ref": "feature/SHOP-7"},
                                      "shop-mail": {"kind": "release"}})
        self.assertEqual((u["slot"], u["mode"], u["source"], u["key"], u["runs"], u["up"]), (0, "kopie", "auswahl", "SHOP-7", {}, False))
        self.assertEqual(u["title"], "SHOP-7 · shop-universe")
        self.assertEqual(u["sel"], {"configs": ["Backend"], "profiles": [], "compose": []})
        self.assertEqual(Path(u["path"]), self.w / ".tinyops-wt" / "u-shop-7")
        lo, hi = universe.PORT_BASE, universe.PORT_BASE + universe.BLOCK
        self.assertTrue(u["ports"] and all(lo <= p["port"] < hi for p in u["ports"]))         # Slot 0: erster Portblock
        for f in ("pom.xml", ".idea/.name", universe.MARK, "universe.env"):
            self.assertIn(f, u["written"])
            self.assertTrue((Path(u["path"]) / f).is_file())
        self.assertEqual(u["written"], sorted(u["written"]))
        self.assertEqual((u["launched"], u["hint"]), (False, "kein IntelliJ im Test"))
        self.assertEqual(self.launched, [u["path"]])                                       # neu: IntelliJ öffnen ist Standard
        stored = self.app.store.uni_all()[0]
        self.assertEqual(set(stored) - {"name", "created"}, DATA_KEYS)
        self.assertEqual({k: stored[k] for k in DATA_KEYS}, {k: u[k] for k in DATA_KEYS})
        self.assertEqual(set(u) - DATA_KEYS, {"name", "launched", "hint"})
        a = self.audits()[0]
        self.assertEqual((a["action"], a["target"]), ("universe.create", "SHOP-7"))
        d = self.detail(a)
        self.assertEqual((d["name"], d["slot"], d["configs"], d["compose"], d["mode"]), ("shop-7", 0, 1, False, "kopie"))
        self.assertEqual(d["repos"], u["repos"])

    def test_old_form_variant_and_mr_source(self):
        self.app.universe_variants({"variants": [{"name": "Web", "template": str(self.agg), "configs": ["Frontend"]}]})
        u = self.app.universe_create({"variant": "web", "name": "mr-41", "key": "SHOP-8",
                                      "source": {"kind": "mr", "host": "gitlab", "project_id": 5, "iid": 41}, "open": False})
        self.assertEqual(self.opened, [({"host": "gitlab", "project_id": 5, "iid": 41}, False)])
        self.assertEqual(u["swap"], {"shop-web": "/x/shop-web-mr41"})
        self.assertEqual(u["repos"]["shop-web"], "MR !41 @ 1a2b3c4d")
        self.assertEqual(u["picks"]["shop-web"], {"kind": "mr"})
        self.assertEqual((u["source"], u["variant"], u["variant_name"], u["title"]), ("mr", "web", "Web", "SHOP-8 · Web"))
        self.assertEqual(u["sel"]["configs"], ["Frontend"])                                # aus der Variante
        self.assertEqual(u["made"], [])
        self.assertEqual(self.launched, [])

    def test_old_form_run_source_takes_ticket(self):
        u = self.app.universe_create({"name": "run-7", "template": str(self.agg), "configs": [], "source": {"kind": "run", "run": 7}})
        self.assertEqual(self.checked, [(7, False)])
        self.assertEqual((u["swap"], u["runs"], u["key"]), ({"shop-web": "/x/shop-web-run7"}, {"shop-web": 7}, "SHOP-9"))
        self.assertEqual(u["repos"]["shop-web"], "Lauf 7")
        self.assertTrue(any("Keine Run-Config" in w for w in u["warnings"]))
        self.assertEqual(self.audits()[0]["target"], "SHOP-9")

    def test_nothing_loaded_warns(self):
        u = self.app.universe_create({"name": "leer", "template": str(self.agg), "configs": ["Backend"], "repos": {}})
        self.assertEqual(set(u["repos"].values()), {"nicht geladen (Release aus Maven)"})
        self.assertTrue(any("Kein Repo geladen" in w for w in u["warnings"]))
        self.assertEqual(self.app.store.uni_all()[0]["warnings"], u["warnings"])

    def test_checks_before_anything_is_made(self):
        for b, msg in (({"name": "A!"}, "Kleinbuchstaben"), ({"name": "ok-1", "template": str(self.w)}, "kein Aggregator")):
            with self.assertRaises(UserError) as cm:
                self.app.universe_create(dict(b, repos={"shop-web": {"kind": "branch", "ref": "feature/SHOP-7"}}))
            self.assertIn(msg, str(cm.exception))
        self.assertFalse((self.w / ".tinyops-wt").exists())
        self.assertEqual(self.audits(), [])

    def test_folder_exists_takes_back_the_new_worktree(self):
        (self.w / ".tinyops-wt" / "u-shop-7").mkdir(parents=True)
        with self.assertRaises(UserError) as cm:
            self.app.universe_create({"name": "shop-7", "template": str(self.agg), "repos": {"shop-web": {"kind": "branch", "ref": "feature/SHOP-7"}}})
        self.assertIn("gibt es schon", str(cm.exception))
        self.assertFalse((self.w / ".tinyops-wt" / "shop-web-u-shop-7").exists())         # der neue Worktree ist wieder weg
        self.assertNotIn("shop-web-u-shop-7", _git(self.w / "shop-web", "worktree", "list"))
        self.assertTrue((self.w / ".tinyops-wt" / "u-shop-7").is_dir())                    # der fremde Ordner bleibt
        self.assertEqual((self.app.store.uni_all(), self.audits()), ([], []))

    def test_update_keeps_folder_slot_and_audits_update(self):
        self.app.universe_create({"name": "eins", "template": str(self.agg), "configs": [], "repos": {}})
        u = self.app.universe_create({"name": "zwei", "key": "SHOP-2", "template": str(self.agg), "configs": [], "repos": {}})
        self.assertEqual(u["slot"], 1)
        u2 = self.app.universe_update({"name": "zwei", "configs": ["Backend"], "repos": {"shop-core": {"kind": "checkout"}}})
        self.assertEqual((u2["path"], u2["slot"], u2["key"], u2["source"]), (u["path"], 1, "SHOP-2", "auswahl"))
        self.assertEqual(self.launched, [str(Path(u["path"]).with_name("u-eins")), u["path"]])   # Bearbeiten öffnet IntelliJ nicht von selbst
        lo = universe.PORT_BASE + universe.BLOCK
        self.assertTrue(all(lo <= p["port"] < lo + universe.BLOCK for p in u2["ports"]))
        a = self.audits()[0]
        self.assertEqual((a["action"], a["target"], self.detail(a)["slot"]), ("universe.update", "SHOP-2", 1))
        self.assertEqual(len(self.app.store.uni_all()), 2)


class Steps(unittest.TestCase):
    """unibuild ohne App: Ersatzadapter protokollieren jede Nebenwirkung."""
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.w, self.agg = make_ws(self.tmp.name)
        self.calls = []

    def tearDown(self):
        self.tmp.cleanup()

    def ports(self, **kw):
        import area_universe
        import unibuild
        c = self.calls

        def rec(name, ret=None):
            return lambda *a, **k: (c.append((name,) + a), ret)[1]

        def branch_wt(repo, ref, name):
            if ref == "kaputt":
                raise UserError("Ungültiger Branch-Name: kaputt")
            path = str(self.w / ".tinyops-wt" / ("%s-u-%s" % (Path(repo).name, name)))
            c.append(("branch_wt", Path(repo).name, ref))
            return path, True
        base = dict(variants={}, have=[], clean=area_universe.clean_variants, src_repo=lambda src: "shop-web", branch_wt=branch_wt,
                    drop_wt=lambda rp, path: c.append(("drop_wt", Path(rp).name)),
                    ide_open=lambda mr: (c.append(("ide_open", mr["iid"])), {"path": "/x/mr", "sha": "abcdef0123"})[1],
                    run_checkout=lambda run: (c.append(("run_checkout", run)), {"path": "/x/run"})[1], run_ticket=lambda run: "T-%d" % run,
                    tpl_git=lambda tpl: "", tpl_wt_add=rec("tpl_wt_add", (0, "")), tpl_wt_drop=rec("tpl_wt_drop"), render=None,
                    unwrite=rec("unwrite"), hide=rec("hide"), save=lambda n, d: c.append(("save", n)),
                    launch=lambda path: (c.append(("launch",)), (True, ""))[1], audit=lambda a, t, **d: c.append(("audit", a, t)))
        base.update(kw)
        return unibuild.Ports(**base)

    def build(self, b, old=None, **kw):
        import unibuild
        self.progress = unibuild.Progress()
        return unibuild.build(dict({"template": str(self.agg), "configs": ["Backend"]}, **b), old, self.ports(**kw), self.progress)

    def test_side_effects_in_order(self):
        u = self.build({"name": "t-1", "repos": {"shop-web": {"kind": "branch", "ref": "feature/T-1"}}})
        self.assertEqual([x[0] for x in self.calls], ["branch_wt", "save", "launch", "audit"])
        self.assertEqual(self.calls[-1], ("audit", "universe.create", "t-1"))
        self.assertEqual(self.progress.done, list(__import__("unibuild").STEPS))
        self.assertEqual(self.progress.failed_at, "")
        self.assertEqual(len(self.progress.undo), 2)                    # eigener Worktree und Ordner des Universums
        self.assertTrue((Path(u["path"]) / universe.MARK).is_file())

    def test_worktree_mode_adds_and_hides(self):
        u = self.build({"name": "t-2", "repos": {}, "open": False}, tpl_git=lambda tpl: tpl)
        self.assertEqual(u["mode"], "worktree")
        self.assertEqual([x[0] for x in self.calls], ["tpl_wt_add", "hide", "save", "audit"])

    def test_failure_in_sources_shows_completed_steps(self):
        with self.assertRaises(UserError):
            self.build({"name": "t-3", "repos": {"shop-core": {"kind": "branch", "ref": "ok"}, "shop-web": {"kind": "branch", "ref": "kaputt"}}})
        self.assertEqual((self.progress.done, self.progress.failed_at), (["auswahl"], "quellen"))
        self.assertEqual(len(self.progress.undo), 1)                    # der erste Worktree ist schon angelegt und wird zurückgenommen
        self.progress.undo[0]()
        self.assertEqual(self.calls[-1], ("drop_wt", "shop-core"))
        self.assertNotIn("save", [x[0] for x in self.calls])

    def test_failure_when_writing_shows_completed_steps(self):
        real = universe.write
        universe.write = lambda *a, **k: (_ for _ in ()).throw(OSError("Platte voll"))
        try:
            with self.assertRaises(OSError):
                self.build({"name": "t-4", "repos": {"shop-web": {"kind": "branch", "ref": "x"}}})
        finally:
            universe.write = real
        self.assertEqual(self.progress.done, ["auswahl", "quellen", "ordner", "plan"])
        self.assertEqual(self.progress.failed_at, "schreiben")
        self.assertEqual([x[0] for x in self.calls], ["branch_wt"])

    def test_checks_fail_before_any_side_effect(self):
        for b, kw in (({"name": "x"}, {}), ({"name": "neu"}, {"have": [{"name": "a"}, {"name": "b"}, {"name": "c"}]}),
                      ({"name": "neu", "template": str(self.w)}, {})):
            with self.assertRaises(UserError):
                self.build(dict(b, repos={"shop-web": {"kind": "branch", "ref": "x"}}), **kw)
            self.assertEqual((self.progress.done, self.progress.undo), ([], []))
        self.assertEqual(self.calls, [])

    def test_sources_mr_run_and_edit_keep(self):
        import unibuild
        info = universe.template_info(str(self.agg))
        p, undo = self.ports(), []
        s = unibuild.sources(info, str(self.agg), {"shop-web": {"kind": "mr"}}, {"kind": "mr", "iid": 41}, None, "n", "", p, undo)
        self.assertEqual((s.swap, s.labels["shop-web"], s.kept["shop-web"], s.drop), ({"shop-web": "/x/mr"}, "MR !41 @ abcdef01", {"kind": "mr"},
                                                                                       ["shop-core", "shop-mail"]))
        s = unibuild.sources(info, str(self.agg), {"shop-web": {"kind": "run"}}, {"kind": "run", "run": 7}, None, "n", "", p, undo)
        self.assertEqual((s.swap, s.runs, s.key, s.labels["shop-web"]), ({"shop-web": "/x/run"}, {"shop-web": 7}, "T-7", "Lauf 7"))
        old = {"swap": {"shop-web": "/x/alt"}, "repos": {"shop-web": "Lauf 3"}, "runs": {"shop-web": 3}, "picks": {"shop-web": {"kind": "run"}},
               "made": [["/r", "/w"]]}
        s = unibuild.sources(info, str(self.agg), {"shop-web": {"kind": "run"}}, {}, old, "n", "K", p, undo)
        self.assertEqual((s.swap, s.runs, s.made, s.key, s.labels["shop-web"]), ({"shop-web": "/x/alt"}, {"shop-web": 3}, [["/r", "/w"]], "K", "Lauf 3"))
        self.assertEqual(undo, [])

    def test_pure_rules(self):
        import area_universe
        import unibuild
        v = {"configs": ["A"], "profiles": ["p"], "compose": []}
        self.assertEqual(unibuild.selection({}, v, area_universe.clean_variants), {"configs": ["A"], "profiles": ["p"], "compose": []})
        self.assertEqual(unibuild.selection({"configs": []}, v, area_universe.clean_variants)["configs"], [])
        self.assertEqual(unibuild.picks_of({}, {"kind": "mr"}, lambda s: "web"), {"web": {"kind": "mr"}})
        self.assertEqual(unibuild.picks_of({}, {"kind": "checkout"}, lambda s: "web"), {})
        self.assertEqual(unibuild.slot_for(None, [{"slot": 0}, {"slot": 2}]), 1)
        self.assertEqual(unibuild.slot_for({"slot": 5}, [{"slot": 5}]), 5)
        self.assertEqual(len(unibuild.warnings({"configs": []}, {"a": unibuild.NOT_LOADED})), 2)
        self.assertEqual(unibuild.warnings({"configs": ["A"]}, {"a": "dein Checkout"}), [])


if __name__ == "__main__":
    unittest.main()
