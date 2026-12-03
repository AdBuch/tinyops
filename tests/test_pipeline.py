"""2026.49.4: Roadmap mit deiner Reihenfolge und Wochenbericht ins private Repo (pipeline.py, area_pipeline.py)."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pipeline  # noqa: E402


def ts(s):
    return datetime.strptime(s, "%Y-%m-%d %H:%M").timestamp()


class Week(unittest.TestCase):
    def test_due_week(self):
        self.assertEqual(pipeline.due_week(ts("2026-12-03 10:00"), 4, 18)[0], "2026-48")     # Donnerstag: noch die vorige
        self.assertEqual(pipeline.due_week(ts("2026-12-04 18:00"), 4, 18)[0], "2026-49")
        self.assertEqual(pipeline.due_week(ts("2026-12-07 08:00"), 4, 18)[0], "2026-49")     # Montag: die verpasste
        self.assertEqual(pipeline.due_week(ts("2027-01-01 19:00"), 4, 18)[0], "2026-53")     # ISO-Jahr
        self.assertEqual(pipeline.label(*pipeline.week_of(ts("2027-01-04 09:00"))), "2027-01")

    def test_cfg(self):
        e = {}
        c = pipeline.clean_cfg({"enabled": True, "repo": "https://github.com/AdBuch/tinyops-feedback.git", "weekday": "4", "hour": 18}, e)
        self.assertEqual((e, c["repo"]), ({}, "AdBuch/tinyops-feedback"))
        pipeline.clean_cfg({"enabled": True, "repo": "a b/c", "weekday": 9}, e)
        self.assertIn("feedback.repo", e)
        self.assertIn("feedback.when", e)


class Roadmap(unittest.TestCase):
    def setUp(self):
        self.items = pipeline.load_items(ROOT / "docs" / "roadmap.json")

    def test_file_is_valid(self):
        ids = [i["id"] for i in self.items]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertTrue(any(i["lane"] == "feature" for i in self.items) and any(i["lane"] == "refactoring" for i in self.items))
        raw = json.loads((ROOT / "docs" / "roadmap.json").read_text(encoding="utf-8"))
        self.assertEqual(len(raw["items"]), len(self.items), "jeder Punkt braucht id, lane und title")

    def test_order_later_done_wishes(self):
        st = pipeline.clean_state({"order": {"feature": ["f-reviews", "gibt-es-nicht", "w-1"]}, "later": ["f-changes"], "notes": {"f-reviews": " zuerst! "},
                                   "wishes": [{"id": "w-1", "lane": "feature", "title": "Mein Wunsch"}, {"id": "x", "lane": "quatsch", "title": "y"}]},
                                  [i["id"] for i in self.items])
        self.assertEqual(st["order"]["feature"], ["f-reviews", "w-1"])
        lanes = pipeline.roadmap_view(self.items, st)
        f = lanes["feature"]
        self.assertEqual([r["id"] for r in f[:3]], ["f-reviews", "w-1", "f-k8s"])
        self.assertEqual(f[0]["note"], "zuerst!")
        self.assertTrue(next(r for r in f if r["id"] == "f-changes")["later"])
        self.assertEqual(pipeline.next_up(lanes, "feature")["id"], "f-reviews")
        done = [r for r in lanes["refactoring"] if r["status"] == "done"]
        self.assertTrue(done and lanes["refactoring"][-1]["status"] == "done")
        lanes2 = pipeline.roadmap_view(self.items, {})
        self.assertNotEqual(pipeline.next_up(lanes2, "feature")["id"], "f-k8s", "blockiert wird übersprungen")

    def test_report(self):
        lanes = pipeline.roadmap_view(self.items, {})
        probs = pipeline.log_problems("2026-12-01 10:00:00 WARNING app: BCS 8 s für DLP-12\n2026-12-01 11:00:00 WARNING app: BCS 9 s für DLP-13\n"
                                      "2026-12-01 11:00:00 INFO    app: nichts\n2025-01-01 10:00:00 ERROR   app: alt\n", ts("2026-11-28 00:00"))
        self.assertEqual(len(probs), 1)
        self.assertEqual((probs[0]["count"], probs[0]["text"]), (2, "BCS # s für #"))
        md, data = pipeline.build_report("2026-49", "2026.49.4", ts("2026-12-04 18:00"), lanes, "## Fehler\n- x", {"ok": 1, "fail": 2, "skip": 0, "open": 3},
                                         "Nutzung", probs)
        self.assertEqual(data["next"]["feature"], pipeline.next_up(lanes, "feature")["id"])
        self.assertEqual(data["schema"], "tinyops.weekly/1")
        for s in ("## Roadmap, deine Reihenfolge", "## Prüfliste", "1 ok, 2 Fehler", "## Warnungen und Fehler", "## Nutzung"):
            self.assertIn(s, md)
        md2, data2 = pipeline.build_report("2026-49", "x", 0)
        self.assertNotIn("## Prüfliste", md2)
        self.assertIsNone(data2["roadmap"])


class Push(unittest.TestCase):
    """Echtes git gegen ein lokales Repo statt GitHub; dieselben Befehle."""
    def test_push_twice_same_week(self):
        tmp = Path(tempfile.mkdtemp())
        bare = tmp / "remote" / "me" / "feedback.git"
        bare.parent.mkdir(parents=True)
        subprocess.run(["git", "init", "-q", "--bare", str(bare)], check=True)
        seen = []

        def git(args, cwd, env):
            assert "x-access-token" not in " ".join(args), "Token nie in der Befehlszeile"
            full = ["git", "-c", "url.%s/.insteadOf=https://github.com/" % (tmp / "remote").as_uri()] + args
            r = subprocess.run(full, cwd=cwd, capture_output=True, text=True, env=dict(os.environ, **env))
            seen.append(args[0])
            return r.returncode, r.stdout, r.stderr
        rec = []
        br = pipeline.push(git, tmp / "w1", "me/feedback", "2026-49", {"bericht.md": "eins"}, "tok", lambda m, w: rec.append((m, w)))
        self.assertEqual(br, "bericht/2026-49")
        pipeline.push(git, tmp / "w2", "me/feedback", "2026-49", {"bericht.md": "zwei"}, "tok")
        log = subprocess.run(["git", "--git-dir", str(bare), "log", "--format=%s", "bericht/2026-49"], capture_output=True, text=True).stdout.split("\n")
        self.assertEqual(log[:2], ["Wochenbericht 2026-49", "Wochenbericht 2026-49"])
        self.assertEqual(subprocess.run(["git", "--git-dir", str(bare), "show", "bericht/2026-49:bericht.md"], capture_output=True, text=True).stdout, "zwei")
        self.assertNotIn("--force", " ".join(seen))
        self.assertEqual(rec, [("GIT", "fetch"), ("GIT", "push")])
        with self.assertRaises(ValueError):
            pipeline.push(git, tmp / "w3", "boese repo", "2026-49", {}, "t")
        env = pipeline.auth_env("geheim")
        self.assertNotIn("geheim", json.dumps(env))                                   # nur base64, nie im Klartext
        self.assertEqual(env["GIT_TERMINAL_PROMPT"], "0")


class Area(unittest.TestCase):
    def setUp(self):
        import server
        self.tmp = Path(tempfile.mkdtemp())
        self.old_home = os.environ.get("TINYOPS_HOME")
        os.environ["TINYOPS_HOME"] = str(self.tmp / "home")
        self.cfgp = self.tmp / "config.json"
        self.cfgp.write_text(json.dumps({"data_dir": str(self.tmp / "data")}))
        self.app = server.App(server.load_config(str(self.cfgp)), False, {}, self.cfgp, watchdog=False)

    def tearDown(self):
        if self.old_home is None:
            os.environ.pop("TINYOPS_HOME", None)
        else:
            os.environ["TINYOPS_HOME"] = self.old_home

    def test_roadmap_save_and_view(self):
        r = self.app.roadmap()
        ids = [x["id"] for x in r["lanes"]["feature"]]
        out = self.app.roadmap_save({"order": {"feature": [ids[3]] + ids[:3]}, "notes": {ids[3]: "bitte zuerst"}})
        self.assertEqual(out["lanes"]["feature"][0]["id"], ids[3])
        self.assertEqual(self.app.roadmap()["lanes"]["feature"][0]["note"], "bitte zuerst")

    def test_settings_tick_and_send(self):
        with self.assertRaises(Exception):
            self.app.feedback_settings({"enabled": True, "repo": ""})
        st = self.app.feedback_settings({"enabled": True, "repo": "me/feedback", "weekday": 4, "hour": 18, "token": "ghp_testtoken123"})
        self.assertTrue(st["token"] and st["enabled"])
        self.assertEqual(json.loads(self.cfgp.read_text())["feedback"]["repo"], "me/feedback")
        self.assertNotIn("ghp_testtoken123", self.cfgp.read_text())
        calls = []
        self.app.feedback_send = lambda week=None, auto=False: calls.append((week, auto)) or {"ok": True}
        since = float(self.app.store.kv_get("feedback.since"))
        self.assertIsNone(self.app._feedback_tick(now=since + 60))                  # Woche vor dem Einschalten: nicht nachholen
        nxt = pipeline.due_week(since + 8 * 86400, 4, 18)
        self.app._feedback_tick(now=since + 8 * 86400)
        self.assertEqual(calls, [(nxt[0], True)])
        prev = self.app.feedback_preview()
        self.assertIn("# Wochenbericht tinyops", prev["markdown"])
        self.assertIn("feature", prev["json"]["roadmap"])

    def test_private_repo_only(self):
        from common import UserError
        import area_pipeline
        old = area_pipeline.Http

        class Fake:
            def __init__(self, *a):
                pass

            def get(self, path):
                return {"private": False}
        area_pipeline.Http = Fake
        try:
            with self.assertRaises(UserError) as e:
                self.app._fb_private("me/feedback", "t")
            self.assertIn("öffentlich", str(e.exception))
        finally:
            area_pipeline.Http = old

    def test_send_is_machine_only(self):
        src = (ROOT / "routes.py").read_text(encoding="utf-8")
        self.assertIn('path == "/api/feedback/send"', src)
        self.assertIn('"/api/settings/feedback"', src)


class ReleaseTool(unittest.TestCase):
    def test_next_and_check(self):
        sys.path.insert(0, str(ROOT / "tools"))
        import release
        from datetime import date
        self.assertEqual(release.next_version("2026.49.3", date(2026, 12, 3)), "2026.49.4")
        self.assertEqual(release.next_version("2026.49.4", date(2026, 12, 7)), "2026.50.1")
        self.assertEqual(release.next_version("0.49.1", date(2026, 12, 3)), "2026.49.1")
        self.assertEqual(release.next_version("2026.53.2", date(2027, 1, 4)), "2027.1.1")
        old = os.environ.get("TINYOPS_FORBIDDEN")
        os.environ["TINYOPS_FORBIDDEN"] = "gibtes" + "nichtimrepo-" + "xyz"       # zusammengesetzt, sonst stünde der Name in dieser Datei
        try:
            v, problems, notes = release.check()
        finally:
            os.environ.pop("TINYOPS_FORBIDDEN") if old is None else os.environ.__setitem__("TINYOPS_FORBIDDEN", old)
        self.assertEqual(problems, [], problems)
        self.assertTrue(any("private Namen: 1 geprüft" in n for n in notes))
        os.environ["TINYOPS_FORBIDDEN"] = "Wochenbericht"                      # steht sicher im Repo
        try:
            _, problems, _ = release.check()
        finally:
            os.environ.pop("TINYOPS_FORBIDDEN") if old is None else os.environ.__setitem__("TINYOPS_FORBIDDEN", old)
        self.assertTrue(any("Private Namen" in p and "Wochenbericht" not in p.split(":", 1)[0] for p in problems))


if __name__ == "__main__":
    unittest.main()
