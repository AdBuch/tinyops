"""2026.50.2: Weiche (Experiment) – Rollen je Aufgabe (/api/crew) und der neue Tab in der Oberfläche."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("TINYOPS_HOME", tempfile.mkdtemp())
import routes  # noqa: E402
import server  # noqa: E402
import ui  # noqa: E402
from common import UserError  # noqa: E402

AGENTS = [{"id": "dev", "name": "Dev", "kind": "custom", "connection": "local", "workspace_root": "/tmp", "cloud": False, "command": "true {prompt_file}"},
          {"id": "rev", "name": "Rev", "kind": "custom", "connection": "local", "workspace_root": "/tmp", "cloud": False, "command": "true {prompt_file}"},
          {"id": "p3", "name": "P3", "kind": "custom", "connection": "local", "workspace_root": "/tmp", "cloud": False, "command": "true {prompt_file}"},
          {"id": "p4", "name": "P4", "kind": "custom", "connection": "local", "workspace_root": "/tmp", "cloud": False, "command": "true {prompt_file}"}]


class Crew(unittest.TestCase):
    def setUp(self):
        self.base = Path(tempfile.mkdtemp())
        c = server.load_config(None)
        c.update(data_dir=str(self.base / "data"), agents=AGENTS, connections=[])
        self.app = server.App(c, False, {}, self.base / "config.json", watchdog=False)

    def test_set_read_and_audit(self):
        r = self.app.crew_set({"task": "T-1", "roles": {"plan": ["dev", "rev", "dev"], "develop": ["dev"], "test": []}})
        self.assertEqual(r["crew"]["T-1"], {"plan": ["dev", "rev"], "develop": ["dev"]})      # doppelt zählt einmal, leere Rollen fallen weg
        self.assertEqual(self.app.crew_view(), r["crew"])
        last = self.app.audit_log.rows(limit=1)[0]
        self.assertEqual((last["action"], last["target"]), ("crew.set", "T-1"))
        self.assertIn("Planer: dev, rev", last["detail"]["crew"])

    def test_limits_and_unknown_agents(self):
        with self.assertRaisesRegex(UserError, "Entwickler: höchstens 1"):
            self.app.crew_set({"task": "T-1", "roles": {"develop": ["dev", "rev"]}})
        with self.assertRaisesRegex(UserError, "Planer: höchstens 3"):
            self.app.crew_set({"task": "T-1", "roles": {"plan": ["dev", "rev", "p3", "p4"]}})
        with self.assertRaisesRegex(UserError, "gibt es nicht"):
            self.app.crew_set({"task": "T-1", "roles": {"review": ["nope"]}})
        for bad in ({"roles": {}}, {"task": "x" * 121, "roles": {}}, {"task": "T-1"}, {"task": "T-1", "roles": {"plan": "dev"}}):
            with self.assertRaises(UserError):
                self.app.crew_set(bad)
        self.assertEqual(self.app.crew_view(), {})                                   # nichts davon wurde gespeichert

    def test_empty_removes_task(self):
        self.app.crew_set({"task": "T-1", "roles": {"review": ["rev"]}})
        self.app.crew_set({"task": "T-2", "roles": {"review": ["rev"]}})
        self.assertEqual(self.app.crew_set({"task": "T-1", "roles": {}})["crew"], {"T-2": {"review": ["rev"]}})

    def test_broken_value_reads_empty(self):
        self.app.store.kv_set("crew", "kein json")
        self.assertEqual(self.app.crew_view(), {})

    def test_routes(self):
        self.assertIn(("GET", "/api/crew"), routes.EXACT)
        self.assertIn(("POST", "/api/crew"), routes.EXACT)


class Page(unittest.TestCase):
    def test_tab_view_and_parts(self):
        page = ui.page(ROOT)
        self.assertIn('data-view="weiche"', page)
        for el in ('id="viewWeiche"', 'id="wList"', 'id="wMain"', 'id="wDock"'):
            self.assertIn(el, page)
        self.assertIn("weiche", ui.PARTS)
        self.assertIn("weiche", ui.CSS_PARTS)
        js = ui.script(ROOT)
        for name in ("function renderWeiche", "/api/crew", "data-wrole", "data-wag"):
            self.assertIn(name, js)
        # Ein Platz je Funktion: die Testumgebung steht in der Aufstellung, nicht ein zweites Mal bei der Entscheidung
        self.assertNotIn("testBtns(", (ROOT / "static" / "js" / "weiche.js").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
