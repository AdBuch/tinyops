"""2026.53.4: «Nur die Änderungen» für ein Projekt, das in tinyops nicht eingerichtet ist."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("TINYOPS_HOME", tempfile.mkdtemp())
import agents  # noqa: E402
import outside  # noqa: E402
import routes  # noqa: E402
import server  # noqa: E402
from common import UserError  # noqa: E402

DIFF = "@@ -1 +1 @@\n-a\n+b\n"
UNKNOWN, KNOWN = 77, 1


class Rules(unittest.TestCase):
    def test_unknown_is_restricted_until_released(self):
        self.assertEqual(agents.data_class(outside.project(7, "x")), "restricted")
        self.assertEqual(agents.data_class(outside.project(7, "x", True)), "internal")

    def test_each_run_has_its_own_entry(self):
        kv = {outside.key(1): outside.dump(outside.project(7, "x", True)), outside.key(2): "kaputt", outside.key(3): json.dumps({"id": 7, "released": "true"})}
        self.assertEqual(outside.of_run({"id": 1, "project_id": 7}, kv.get)["data_class"], "internal")
        self.assertIsNone(outside.of_run({"id": 1, "project_id": 8}, kv.get), "gilt nur für dieses Projekt")
        self.assertIsNone(outside.of_run({"id": 2, "project_id": 7}, kv.get))
        self.assertEqual(outside.of_run({"id": 3, "project_id": 7}, kv.get)["data_class"], "restricted", "nur ein echtes Ja gibt frei")
        self.assertIsNone(outside.of_run({"id": 4, "project_id": 7, "resume_of": "1"}, kv.get), "keine Suche über frühere Läufe")
        self.assertIsNone(outside.of_session({"id": 1, "project_id": 7, "mode": "worktree"}, kv.get))


class Start(unittest.TestCase):
    def setUp(self):
        self.d = d = Path(tempfile.mkdtemp())
        (d / "ws").mkdir()
        c = server.load_config(None)
        ag = {"kind": "goose", "model": "m", "connection": "local", "workspace_root": str(d / "ws")}
        c.update(data_dir=str(d / "data"), projects=[{"id": KNOWN, "name": "core", "data_class": "restricted"}], connections=[],
                 agents=[dict(ag, id="lokal", name="Qwen", cloud=False), dict(ag, id="wolke", name="Wolke", cloud=True), dict(ag, id="getarnt", name="Getarnt", cloud=False, model="gpt-5")])
        self.app = app = server.App(c, False, {}, d / "config.json", watchdog=False)
        it = {"host": "gitlab", "iid": 9, "branch": "b", "title": "T", "sha": "c0ffee", "author": "anna", "keys": [], "url": "u", "project": "fremd"}
        app._find_mr = lambda host, pid, iid: dict(it, project_id=pid)

        class C:
            def mr(s, p, i): return {"sha": "c0ffee1234567890"}
            def mr_detail(s, p, i): return {}
            def mr_changes(s, p, i): return [{"new_path": "a.txt", "old_path": "a.txt", "diff": DIFF}]
            def file_at(s, p, path, ref): return b"b\n"
        app.client = C()
        self.svc = app.agents
        self.svc._local_start = lambda a, rid, wd, prompt, sess=None: self.started.append((a["id"], wd))
        self.started, self.log = [], []
        app.audit = lambda *a, **k: self.log.append((a, k))

    def ref(self, pid=UNKNOWN, **kw):
        return dict({"project_id": pid, "iid": 9}, **kw)

    def rows(self, pid):
        o = self.app.review_options(self.ref(pid))
        return o["known"], {a["id"]: (a["ok"], a["release"]) for a in o["agents"]}

    def test_choice(self):
        self.assertEqual(self.rows(UNKNOWN), (False, {"lokal": (True, False), "wolke": (False, True), "getarnt": (False, True)}))
        self.assertEqual(self.rows(KNOWN), (True, {"lokal": (True, False), "wolke": (False, False), "getarnt": (False, False)}), "eingerichtet: die Datenklasse gilt, kein Haken")

    def test_local_agent_runs_in_its_own_folder_and_is_cleaned(self):
        r = self.app.review_start(self.ref(agent="lokal", api=True))
        self.assertTrue(r["api"])
        wd = Path(self.started[0][1])
        self.assertEqual((wd / "files" / "a.txt").read_text(), "b\n")
        self.assertTrue((wd / "MR.diff").is_file())
        run = self.svc.store.agent_run(r["id"])
        self.assertEqual((run["mode"], run["status"], outside.of_run(run, self.svc.store.kv_get)["data_class"]), ("api", "läuft", "restricted"))
        self.assertEqual(json.loads(run["mr"])["iid"], 9)
        self.svc.store.agent_run_update(r["id"], status="fertig")
        self.svc.remove(r["id"])
        self.assertFalse(wd.exists(), "der Ordner verschwindet auch ohne eingerichtetes Projekt")

    def test_cloud_needs_the_tick_for_this_review(self):
        for bad in ({}, {"cloud_ok": "true"}, {"cloud_ok": 1}):
            with self.assertRaises(UserError):
                self.app.review_start(self.ref(agent="wolke", **bad))
        self.assertEqual(self.started, [])
        self.app.review_start(self.ref(agent="wolke", cloud_ok=True))
        self.assertEqual(self.started[0][0], "wolke")
        k = next(k for a, k in self.log if a[0] == "review.start")
        self.assertEqual((k["unknown_project"], k["cloud_released"]), (True, True))
        self.assertFalse(self.rows(UNKNOWN)[1]["wolke"][0], "der Haken gilt nicht fürs nächste Review")

    def test_tick_never_opens_a_configured_project(self):
        with self.assertRaises(UserError):
            self.app.review_start(self.ref(KNOWN, agent="wolke", cloud_ok=True, api=True))
        self.assertEqual(self.started, [])

    def test_tick_only_at_the_machine(self):
        with self.assertRaises(UserError):
            self.app.review_start(self.ref(agent="wolke", cloud_ok=True), here=False)
        for other in (True, False):
            app, r = mock.Mock(), mock.Mock()
            r.other_device.return_value = other
            routes.EXACT[("POST", "/api/review/start")](app, {}, r)
            self.assertEqual(app.review_start.call_args.kwargs["here"], not other)

    def test_never_with_a_repository(self):
        with self.assertRaises(UserError):
            self.app.review_start(self.ref(agent="lokal", api=False))
        with self.assertRaises(agents.AgentError):
            self.svc.assign("lokal", "X-1", UNKNOWN, "b", "t")
        r = self.app.review_start(self.ref(agent="lokal"))                    # ohne Angabe (Weiche, Sprache): nur die Änderungen
        self.assertTrue(r["api"])
        rid = self.svc.assign("lokal", "X-2", UNKNOWN, "b", "t", outside_p=outside.project(UNKNOWN, "x"))
        with self.assertRaises(agents.AgentError):
            self.svc.start(rid, "x", UNKNOWN, "b", phase="review")            # ohne Dateien wäre es ein Worktree

    def again(self, rid):
        old = self.svc.store.agent_run(rid)
        self.svc.store.agent_run_update(rid, status="fertig")
        with mock.patch.object(self.svc, "can_continue", return_value=(True, "")), mock.patch.object(self.svc, "_local_prepare", return_value=old["wt"]):
            return self.app.agent_action("continue", {"run": rid, "text": "Warum?"})["id"]

    def test_follow_up_survives_removing_the_first_run(self):
        first = self.app.review_start(self.ref(agent="wolke", cloud_ok=True))["id"]
        second = self.again(first)
        self.assertEqual(self.svc.store.agent_run(second)["mode"], "api")
        self.svc.remove(first)
        third = self.again(second)                                   # Review vom 29.12.: die Angabe steht bei jedem Lauf selbst
        self.assertEqual(self.svc.store.agent_run(third)["mode"], "api")

    def test_release_never_reaches_a_run_with_a_repository(self):
        """Review vom 29.12.: freigegeben, später eingerichtet, neue Worktree-Sitzung, Eintrag wieder entfernt: die alte Freigabe gilt dort nicht."""
        first = self.app.review_start(self.ref(agent="wolke", cloud_ok=True))["id"]
        rid = self.svc.store.agent_run_add("wolke", "X-9", UNKNOWN, "b", "t")
        self.svc.store.agent_run_update(rid, mode="worktree", resume_of=str(first), fresh="1", wt=str(self.d), session="s", status="fertig")
        n = len(self.started)
        with self.assertRaises(UserError):
            self.again(rid)
        new = self.svc.assign("wolke", "X-10", UNKNOWN, "b", "t", outside_p=outside.project(UNKNOWN, "x", True))
        with self.assertRaises(agents.AgentError):                   # auch mit eigener Angabe nie auf einem Ordner mit Repository
            self.svc.start(new, "x", UNKNOWN, "b", resume=self.svc.store.agent_run(rid))
        self.assertEqual(len(self.started), n)


if __name__ == "__main__":
    unittest.main()
