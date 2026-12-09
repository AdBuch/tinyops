"""2026.50.2: Ticket abgeschlossen → Worktrees und Universen aufräumen (wtclean.closed_plan, App.closed_worktrees/closed_clean)."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import wtclean  # noqa: E402


def w(path, ticket="", can=True, why="", kind=None, branch="agent/x"):
    return {"path": path, "ticket": ticket, "can": can, "why": why, "kind": kind or wtclean.kind_of(path)[0], "branch": branch}


class Rules(unittest.TestCase):
    def test_closed(self):
        cards = {"T-1": {"stage": "impl"}, "T-2": {"stage": "done"}}
        self.assertFalse(wtclean.ticket_closed("T-1", cards))
        self.assertTrue(wtclean.ticket_closed("T-2", cards))
        self.assertTrue(wtclean.ticket_closed("T-9", cards))            # kennt tinyops nicht mehr als offene Aufgabe
        self.assertFalse(wtclean.ticket_closed("", cards))

    def test_universe_worktrees_recognized(self):
        self.assertEqual(wtclean.kind_of("/w/.tinyops-wt/u-t-2")[0], "universe")
        self.assertEqual(wtclean.kind_of("/w/.tinyops-wt/shop-web-u-t-2")[0], "universe")
        self.assertEqual(wtclean.universe_name("/w/.tinyops-wt/shop-web-u-t-2"), "t-2")
        self.assertEqual(wtclean.kind_of("/w/.tinyops-wt/41")[0], "agent")

    def test_plan(self):
        cards = {"T-1": {"stage": "impl"}, "T-2": {"stage": "done"}}
        locs = [{"id": "local", "name": "Dieser Rechner", "items": [w("/w/.tinyops-wt/41", "T-2"), w("/w/.tinyops-wt/42", "T-1"),
                                                                   w("/w/.tinyops-wt/43", "T-2", can=False, why="2 geänderte Dateien"),
                                                                   w("/w/.tinyops-wt/u-t2", "T-2", can=False)]},
                {"id": "devops", "name": "devops (SSH)", "items": [w("/home/a/.tinyops-wt/44", "T-9")]}]
        unis = [{"name": "t2", "key": "T-2", "path": "/w/.tinyops-wt/u-t2"}, {"name": "t1", "key": "T-1", "path": "/w/.tinyops-wt/u-t1"}]
        p = wtclean.closed_plan(locs, unis, cards)
        self.assertEqual([u["name"] for u in p["universes"]], ["t2"])
        self.assertEqual(sorted((i["loc"], i["path"]) for i in p["items"]), [("devops", "/home/a/.tinyops-wt/44"), ("local", "/w/.tinyops-wt/41")])
        self.assertEqual([(i["path"], i["why"]) for i in p["kept"]], [("/w/.tinyops-wt/43", "2 geänderte Dateien")])   # Geändertes bleibt


class App(unittest.TestCase):
    def setUp(self):
        import server
        self.tmp = tempfile.TemporaryDirectory()
        cfgp = Path(self.tmp.name) / "config.json"
        cfgp.write_text(json.dumps({"data_dir": str(Path(self.tmp.name) / "data")}))
        self.app = server.App(server.load_config(str(cfgp)), False, {}, cfgp, watchdog=False)
        self.app._cards = {"T-1": {"stage": "impl"}}
        self.app.worktrees = lambda: {"locations": [{"id": "local", "name": "Dieser Rechner", "error": "",
                                                     "items": [w("/w/.tinyops-wt/41", "T-2"), w("/w/.tinyops-wt/42", "T-1")]}]}
        self.cleaned, self.removed = [], []
        self.app.worktrees_clean = lambda b: (self.cleaned.append(b), {"removed": len(b["paths"]), "kept": []})[1]
        self.app._uni_remove = lambda u, force: (self.removed.append(u["name"]), {"ok": True, "kept": []})[1]
        self.app.store.uni_set("t2", {"path": "/w/.tinyops-wt/u-t2", "key": "T-2", "slot": 1})

    def tearDown(self):
        self.tmp.cleanup()

    def test_clean_only_closed_and_only_chosen(self):
        p = self.app.closed_worktrees()
        self.assertEqual(([u["name"] for u in p["universes"]], [i["path"] for i in p["items"]]), (["t2"], ["/w/.tinyops-wt/41"]))
        r = self.app.closed_clean({"keys": ["T-7"]})                     # anderes Ticket: nichts
        self.assertEqual((r["removed"], r["universes"], self.cleaned, self.removed), (0, 0, [], []))
        r = self.app.closed_clean({"keys": ["T-2"]})
        self.assertEqual((r["removed"], r["universes"]), (1, 1))
        self.assertEqual(self.cleaned, [{"loc": "local", "paths": ["/w/.tinyops-wt/41"]}])
        self.assertEqual(self.removed, ["t2"])
        self.assertEqual(self.app.audit_log.rows(limit=1)[0]["action"], "worktree.closed")


if __name__ == "__main__":
    unittest.main()
