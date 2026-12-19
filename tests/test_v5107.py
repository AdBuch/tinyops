"""2026.51.7, Endspurt A (erster Teil): Branch-Karte je Aufgabe gegen git geprüft, Aufräumen beim Abschluss von selbst (E27)."""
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
sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ.setdefault("TINYOPS_HOME", tempfile.mkdtemp())
import branchmap as bm  # noqa: E402
import server  # noqa: E402
import ui  # noqa: E402
import wtclean  # noqa: E402

DAY = 86400


def wt(path, branch="", **kw):
    return dict({"repo": "/r", "path": path, "branch": branch, "sha": "abc123", "exists": True, "dirty": 0, "age_s": 60, "on_ref": True,
                 "pushed": False, "kind": "agent", "run": None, "ticket": "", "can": True, "why": ""}, **kw)


RUNS = [{"id": 7, "agent": "a1", "project_id": 1, "branch": "feature/DLP-7-export", "out_branch": "agent/DLP-7-7", "mode": "worktree", "status": "fertig",
         "taken": "", "phase": "develop", "mr": None},
        {"id": 8, "agent": "a2", "project_id": 2, "branch": "feature/DLP-7-export", "out_branch": "agent/DLP-7-8", "mode": "worktree", "status": "läuft",
         "taken": "", "phase": "develop", "mr": None},
        {"id": 9, "agent": "a1", "project_id": 1, "branch": "feature/DLP-7-export", "out_branch": "agent/DLP-7-9", "mode": "worktree", "status": "fertig",
         "taken": "agent/DLP-7-9", "phase": "test", "mr": None},
        {"id": 10, "agent": "a3", "project_id": 1, "branch": "fremd", "out_branch": "", "mode": "api", "status": "fertig", "taken": "", "phase": "review",
         "mr": '{"iid": 3}'}]
CARD = {"id": "DLP-7", "stage": "impl", "items": [{"kind": "mr", "project_id": 1, "iid": 12, "branch": "feature/DLP-7-export", "url": "https://gl/mr/12",
                                                   "title": "Export", "draft": True}, {"kind": "branch", "project_id": 2, "branch": "feature/DLP-7-export"}]}
LOCS = [{"id": "local", "name": "dieser Rechner", "error": "", "items": [
            wt("/w/core/.tinyops-wt/7", "agent/DLP-7-7", run=7, ticket="DLP-7", pushed=False, age_s=4 * DAY),
            wt("/w/core/.tinyops-wt/9", "main", run=9, ticket="DLP-7", pushed=True),
            wt("/w/core/.tinyops-wt/core-u-dlp-7", "feature/DLP-7-export", kind="universe", ticket="DLP-7"),
            wt("/w/core/.tinyops-wt/3", "agent/OTHER-3", run=3, ticket="OTHER-1")]},
        {"id": "c1", "name": "Agenten-Rechner", "error": "", "items": [
            wt("/h/ui/.tinyops-wt/8", "agent/DLP-7-8", run=8, ticket="DLP-7", dirty=4),
            wt("/h/ui/.tinyops-wt/77", "", run=None, ticket="DLP-7", on_ref=False, kind="other", can=False, why="Commit liegt auf keinem Branch")]},
        {"id": "c2", "name": "zweiter Rechner", "error": "ssh: keine Verbindung", "items": []}]
UNIS = [{"name": "dlp-7", "key": "DLP-7", "path": "/u/dlp-7", "repos": {"core": "feature/DLP-7-export", "ui": "release"}, "up": True},
        {"name": "andere", "key": "OTHER-1", "path": "/u/andere", "repos": {}, "up": False}]


class Warnings(unittest.TestCase):
    def test_cases(self):
        run = {"id": 1, "mode": "worktree", "out_branch": "agent/X-1", "status": "fertig"}
        self.assertEqual(bm.warnings(wt("/a", "agent/X-1", pushed=True), run), [])
        self.assertEqual(bm.warnings(wt("/a", "agent/X-1"), run), ["nicht gepusht"])
        self.assertEqual(bm.warnings(wt("/a", "main", pushed=True), run), ["falscher Branch: main statt agent/X-1"])
        self.assertEqual(bm.warnings(wt("/a", exists=False), run), ["Ordner fehlt, nur der Eintrag in git"])
        self.assertEqual(bm.warnings(wt("/a", "", on_ref=False, pushed=True), run),
                         ["kein Branch ausgecheckt (detached HEAD) statt agent/X-1", "Commit liegt auf keinem Branch"])
        self.assertEqual(bm.warnings(wt("/a", "agent/X-1", dirty=2, pushed=True, age_s=5 * DAY), run),
                         ["2 geänderte Dateien, nicht committet", "seit 5 Tagen unberührt"])
        busy = dict(run, status="läuft")
        self.assertEqual(bm.warnings(wt("/a", "agent/X-1", dirty=9, age_s=9 * DAY), busy), [], "ein laufender Agent darf ändern")
        self.assertEqual(bm.warnings(wt("/a", "main", dirty=9), busy), ["falscher Branch: main statt agent/X-1"])
        self.assertEqual(bm.warnings(wt("/a", "x", kind="ide", pushed=None), None), [], "IntelliJ-Worktree: kein Soll-Branch, gepusht unbekannt")
        self.assertEqual(bm.warnings(wt("/a", "", pushed=True), run), ["kein Branch ausgecheckt (detached HEAD) statt agent/X-1"],
                         "abgelöster HEAD mit Commit auf einem Branch (Review vom 18.12.)")
        self.assertEqual(bm.warnings(wt("/a", "", pushed=True), busy), ["kein Branch ausgecheckt (detached HEAD) statt agent/X-1"])

    def test_transient(self):
        self.assertTrue(wtclean.transient("Lauf 8 läuft"))
        self.assertTrue(wtclean.transient("Lauf 12 zugewiesen"))
        self.assertTrue(wtclean.transient("ein laufender Lauf arbeitet darin"))
        for why in ("3 geänderte Dateien", "Commit liegt auf keinem Branch", "", None):
            self.assertFalse(wtclean.transient(why), why)

    def test_continuation_in_old_folder(self):
        """Eine Fortsetzung arbeitet im Ordner ihres Vorgängers; der Ordner gilt dann als belegt (Review vom 18.12.)."""
        runs = [{"id": 7, "status": "fertig", "wt": ""}, {"id": 12, "status": "läuft", "wt": "/h/ws/.tinyops-wt/7/"},
                {"id": 13, "status": "zugewiesen", "wt": "/h/ws/.tinyops-wt/integrate-x"}, {"id": 14, "status": "fertig", "wt": "/h/ws/.tinyops-wt/14"}]
        busy = wtclean.busy_of(runs)
        self.assertEqual(busy, ({"/h/ws/.tinyops-wt/7", "/h/ws/.tinyops-wt/integrate-x"}, {7}))
        self.assertTrue(wtclean.in_use({"path": "/home/me/ws/.tinyops-wt/7"}, busy), "auch wenn der Ort den Pfad anders schreibt")
        self.assertTrue(wtclean.in_use({"path": "/h/ws/.tinyops-wt/integrate-x"}, busy))
        self.assertFalse(wtclean.in_use({"path": "/h/ws/.tinyops-wt/14"}, busy))
        waiting = [{"id": 20, "status": "fertig", "wt": "/h/ws/.tinyops-wt/7"}, {"id": 21, "status": "zugewiesen", "wt": "", "resume_of": "20"}]
        self.assertTrue(wtclean.in_use({"path": "/h/ws/.tinyops-wt/7"}, wtclean.busy_of(waiting)),
                        "zugewiesene Fortsetzung ohne eigenen Ordner: der Ordner des Vorgängers ist belegt")
        self.assertTrue(wtclean.in_use({"path": "/h/ws/.tinyops-wt/20"}, wtclean.busy_of(waiting)))
        r7 = {"id": 7, "mode": "worktree", "out_branch": "agent/X-7", "status": "fertig", "project_id": 1, "branch": "f"}
        m = bm.build("X", None, [r7, dict(runs[1], mode="worktree", out_branch="", project_id=1, branch="f")],
                     [{"id": "l", "name": "hier", "items": [wt("/h/ws/.tinyops-wt/7", "agent/X-7", run=7, ticket="X", dirty=3)]}], [])
        self.assertEqual(m["repos"][0]["worktrees"][0]["warnings"], [], "läuft: geändert ist normal, nicht «liegen gelassen»")


class Build(unittest.TestCase):
    def test_map(self):
        m = bm.build("DLP-7", CARD, RUNS, LOCS, UNIS, {1: "core", 2: "ui"}, {"done": True, "removed": 2, "kept": [], "ts": 1, "tries": 1})
        self.assertEqual([r["name"] for r in m["repos"]], ["core", "ui", "ohne Projekt"])
        core, ui_, none = m["repos"]
        self.assertEqual(core["feature"], ["feature/DLP-7-export"])
        self.assertNotIn("fremd", core["feature"], "Reviews fremder MRs gehören nicht auf die Karte")
        self.assertEqual([(a["branch"], a["taken"]) for a in core["agent_branches"]], [("agent/DLP-7-7", False), ("agent/DLP-7-9", True)])
        self.assertEqual(core["mrs"], [{"iid": 12, "url": "https://gl/mr/12", "branch": "feature/DLP-7-export", "title": "Export", "draft": True}])
        self.assertEqual({w["path"]: w["warnings"] for w in core["worktrees"]},
                         {"/w/core/.tinyops-wt/7": ["nicht gepusht", "seit 4 Tagen unberührt"], "/w/core/.tinyops-wt/9": ["falscher Branch: main statt agent/DLP-7-9"]})
        self.assertEqual([(w["where"], w["warnings"]) for w in ui_["worktrees"]], [("Agenten-Rechner", [])], "läuft: geändert ist normal")
        self.assertEqual([w["warnings"] for w in none["worktrees"]], [["Commit liegt auf keinem Branch"]])
        self.assertEqual([u["name"] for u in m["universes"]], ["dlp-7"])
        self.assertEqual((m["worktrees"], m["warnings"], m["ok"]), (4, 3, False))
        self.assertEqual(m["errors"], [{"where": "zweiter Rechner", "error": "ssh: keine Verbindung"}])
        self.assertTrue(m["cleanup"]["done"])
        self.assertNotIn("/w/core/.tinyops-wt/core-u-dlp-7", json.dumps(m["repos"]), "Worktrees eines Universums stehen beim Universum")

    def test_empty(self):
        m = bm.build("NEU-1", None, [], [], [])
        self.assertEqual((m["repos"], m["universes"], m["ok"], m["cleanup"]), ([], [], True, None))


class Cleanup(unittest.TestCase):
    CARDS = {"A-1": {"stage": "done"}, "A-2": {"stage": "impl"}, "A-3": {"stage": "done"}, "A-4": {"stage": "done"}, "A-5": {"stage": "done"}}

    def test_due(self):
        now = 10 * DAY
        st = {"A-3": {"done": True}, "A-4": {"tries": 1, "ts": now - 60}, "A-5": {"tries": 3, "ts": now - 2 * DAY}}
        self.assertEqual(bm.cleanup_due(self.CARDS, st, now), ["A-1"])
        self.assertEqual(bm.cleanup_due(self.CARDS, dict(st, **{"A-4": {"tries": 1, "ts": now - 3700}}), now), ["A-1", "A-4"], "nach einer Stunde noch einmal")
        self.assertEqual(bm.cleanup_due({"GONE": None}, {}, now), [], "nur «Fertig», nie bloss unbekannt")

    def test_reopen_and_record(self):
        st = {"A-1": {"done": True}, "A-2": {"done": True}, "WEG-1": {"done": True}}
        self.assertEqual(set(bm.reopened(self.CARDS, st)), {"A-1", "WEG-1"}, "A-2 wieder offen: beim nächsten Abschluss neu")
        s = bm.record({}, "A-1", 2, [{"path": "/p", "why": "3 geänderte Dateien"}], [], 100)
        self.assertEqual((s["A-1"]["done"], s["A-1"]["removed"], s["A-1"]["tries"]), (True, 2, 1))
        s = bm.record({}, "A-1", 0, [], [{"where": "c1", "error": "weg"}], 100)
        s = bm.record(s, "A-1", 1, [], [], 5000)
        self.assertEqual((s["A-1"]["done"], s["A-1"]["removed"], s["A-1"]["tries"]), (True, 1, 2))


class Scan(unittest.TestCase):
    """Der Scan sagt jetzt auch, ob der Commit eines Worktrees gepusht ist; alte Ausgaben ohne das Feld bleiben lesbar."""
    def test_parse_old_and_new(self):
        rows, _ = wtclean.parse_scan("W\t/r\t/r/.tinyops-wt/1\tb\tabc\t1\t0\t5\t1\nW\t/r\t/r/.tinyops-wt/2\tb\tabc\t1\t0\t5\t1\t1\n")
        self.assertEqual([r["pushed"] for r in rows], [None, True])

    @unittest.skipUnless(shutil.which("git") and shutil.which("sh"), "braucht git und sh")
    def test_real_git(self):
        d = Path(tempfile.mkdtemp())
        g = lambda *a, cwd=None: subprocess.run(["git", *a], cwd=cwd, check=True, capture_output=True,          # noqa: E731
                                                env=dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@x", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@x"))
        g("init", "-q", "--bare", str(d / "remote.git"))
        g("init", "-q", "-b", "main", str(d / "repo"))
        (d / "repo" / "a.txt").write_text("a\n")
        g("add", ".", cwd=d / "repo")
        g("commit", "-qm", "a", cwd=d / "repo")
        g("remote", "add", "origin", str(d / "remote.git"), cwd=d / "repo")
        g("push", "-q", "origin", "main", cwd=d / "repo")
        g("worktree", "add", "-q", "-b", "agent/X-1", str(d / ".tinyops-wt" / "1"), "main", cwd=d / "repo")
        g("worktree", "add", "-q", "-b", "agent/X-2", str(d / ".tinyops-wt" / "2"), "main", cwd=d / "repo")
        (d / ".tinyops-wt" / "2" / "b.txt").write_text("b\n")
        g("add", ".", cwd=d / ".tinyops-wt" / "2")
        g("commit", "-qm", "b", cwd=d / ".tinyops-wt" / "2")
        out = subprocess.run(["sh", "-c", wtclean.scan_script([str(d / "repo")])], capture_output=True, text=True).stdout
        rows, _ = wtclean.parse_scan(out)
        self.assertEqual({r["path"].rsplit("/", 1)[-1]: r["pushed"] for r in rows}, {"1": True, "2": False})
        self.assertTrue(wtclean.scan_complete(out), "der echte Scan endet mit der Abschlusszeile")
        self.assertFalse(wtclean.scan_complete(out[:out.index("Z\tende")]), "ohne Abschluss: unvollständig (Review vom 19.12.)")
        g("worktree", "add", "-q", "-b", "agent/X-3", str(d / ".tinyops-wt" / "3"), "main", cwd=d / "repo")
        g("worktree", "add", "-q", "-b", "agent/X-4", str(d / ".tinyops-wt" / "4"), "main", cwd=d / "repo")
        g("worktree", "lock", str(d / ".tinyops-wt" / "3"), cwd=d / "repo")
        shutil.rmtree(d / ".tinyops-wt" / "3")
        shutil.rmtree(d / ".tinyops-wt" / "4")
        gone = [(str(d / "repo"), str(d / ".tinyops-wt" / n)) for n in ("3", "4")]
        res = wtclean.parse_clean(subprocess.run(["sh", "-c", wtclean.clean_script(gone)], capture_output=True, text=True).stdout)
        self.assertEqual({k.rsplit("/", 1)[-1]: (v["ok"], v["fail"]) for k, v in res.items()}, {"3": (False, True), "4": (True, False)},
                         "gesperrter Eintrag bleibt trotz prune: fail; ungesperrter fehlender Ordner: Eintrag weg (Review vom 19.12.)")
        (d / ".tinyops-wt" / "1" / "neu.txt").write_text("geändert\n")
        out = subprocess.run(["sh", "-c", wtclean.clean_script([(str(d / "repo"), r["path"]) for r in rows])], capture_output=True, text=True).stdout
        res = wtclean.parse_clean(out)
        self.assertEqual({k.rsplit("/", 1)[-1]: (v["ok"], v["fail"]) for k, v in res.items()}, {"1": (False, False), "2": (True, False)},
                         "geändert bleibt (keep), sauber mit Commit auf seinem Branch geht")
        self.assertEqual(wtclean.parse_clean("R\t/p\tfail\tfatal: locked\n"), {"/p": {"ok": False, "fail": True, "msg": "fatal: locked"}})


class InApp(unittest.TestCase):
    """Karte und Aufräumen in der App, mit Ersatz für den Scan und das Entfernen am Ort."""
    def setUp(self):
        d = Path(tempfile.mkdtemp())
        c = server.load_config(None)
        c.update(data_dir=str(d / "data"), projects=[{"id": 1, "name": "core"}, {"id": 2, "name": "ui"}], connections=[],
                 agents=[{"id": "a1", "name": "Qwen", "kind": "goose", "model": "qwen3", "cloud": False, "connection": "local", "workspace_root": str(d / "ws")}])
        self.app = app = server.App(c, False, {}, d / "config.json", watchdog=False)
        self.scans, self.cleaned = 0, []
        self.locs = json.loads(json.dumps(LOCS))

        def worktrees():
            self.scans += 1
            return {"locations": self.locs, "total": 0, "can": 0}

        def clean(b):
            self.cleaned.append((b["loc"], sorted(b["paths"])))
            return {"removed": len(b["paths"]), "kept": [], "message": ""}
        app.worktrees, app.worktrees_clean = worktrees, clean
        rid = app.agents.store.agent_run_add("a1", "DLP-7", 1, "feature/DLP-7-export", "Export")
        app.agents.store.agent_run_update(rid, status="fertig", out_branch="agent/DLP-7-%d" % rid, mode="worktree")
        app._cards = {"DLP-7": dict(CARD, stage="done"), "DLP-8": {"id": "DLP-8", "stage": "impl", "items": []}}

    def test_branch_map(self):
        m = self.app.branch_map("DLP-7")
        self.assertEqual([r["name"] for r in m["repos"]][:2], ["core", "ui"])
        self.app.branch_map("DLP-7")
        self.assertEqual(self.scans, 1, "eine Minute gemerkt")
        self.app.branch_map("DLP-7", fresh=True)
        self.assertEqual(self.scans, 2)
        with self.assertRaises(server.UserError):
            self.app.branch_map("")

    def test_cleanup_once_and_only_done(self):
        self.locs[1]["items"][0].update(can=False, why="Lauf 8 läuft")
        self.assertEqual(self.app.cleanup_tick(), ["DLP-7"])
        self.assertEqual(self.cleaned, [("local", ["/w/core/.tinyops-wt/7", "/w/core/.tinyops-wt/9"])],
                         "nur was weg kann, nicht der laufende, nicht das Universum, nicht OTHER-1")
        st = json.loads(self.app.store.kv_get("aufraeumen"))["DLP-7"]
        self.assertEqual((st["done"], st["removed"], st["tries"]), (False, 2, 1), "ein Ort nicht erreichbar: später noch einmal")
        self.assertIn({"where": "Läufe", "error": "1 Worktrees noch von laufenden Läufen belegt"}, st["errors"],
                      "belegt ist nur für den Moment: der Versuch bleibt offen")
        self.assertEqual(self.app.cleanup_tick(), [], "nicht vor einer Stunde")
        self.locs[2]["error"] = ""
        self.locs[1]["items"][0].update(can=True, why="")                   # Lauf 8 ist inzwischen fertig
        s = json.loads(self.app.store.kv_get("aufraeumen"))
        s["DLP-7"]["ts"] -= 3700
        self.app.store.kv_set("aufraeumen", json.dumps(s))
        self.assertEqual(self.app.cleanup_tick(), ["DLP-7"])
        self.assertTrue(json.loads(self.app.store.kv_get("aufraeumen"))["DLP-7"]["done"])
        self.assertEqual(self.app.cleanup_tick(), [], "erledigt: nicht noch einmal")
        self.assertEqual(self.app.branch_map("DLP-7", fresh=True)["cleanup"]["removed"], 5)
        a = [r for r in self.app.audit_log.export() if r["action"] == "worktree.auto"]
        self.assertEqual(len(a), 2)
        self.app._cards["DLP-7"]["stage"] = "impl"
        self.app.cleanup_tick()
        self.assertNotIn("DLP-7", json.loads(self.app.store.kv_get("aufraeumen")), "wieder geöffnet: Stand vergessen")

    def test_ssh_gone_while_removing(self):
        """Der Ort war beim Einlesen da, beim Entfernen nicht mehr: der Versuch zählt, nicht erledigt (Review vom 18.12.)."""
        from agent_rules import AgentError
        self.locs[2]["error"] = ""

        def gone(b):
            raise AgentError("SSH: keine Verbindung (Exit 255)")
        self.app.worktrees_clean = gone
        self.assertEqual(self.app.cleanup_tick(), ["DLP-7"])
        st = json.loads(self.app.store.kv_get("aufraeumen"))["DLP-7"]
        self.assertEqual((st["done"], st["tries"], st["errors"][0]["error"]), (False, 1, "SSH: keine Verbindung (Exit 255)"))
        self.assertEqual(self.app.cleanup_tick(), [], "nächster Versuch erst nach einer Stunde, nicht alle 10 Minuten")

    def test_failed_or_unconfirmed_removal_is_not_done(self):
        """Das Skript am Ort scheitert ohne Ausnahme (Exit 1, keine Zeilen) oder git entfernt nicht: Versuch nicht erledigt (Review vom 18.12.)."""
        app = InApp.real(self)
        app._cards = {"DLP-9": {"stage": "done"}}
        rid = app.agents.store.agent_run_add("a1", "DLP-9", 1, "f", "x")
        app.agents.store.agent_run_update(rid, status="fertig", mode="worktree")
        app._wt_locations = lambda: [{"id": "local", "name": "hier", "agents": [], "conn": None, "repos": {"/w/core": "/w/core"}}]
        scan = "W\t/w/core\t/w/core/.tinyops-wt/%d\tagent/DLP-9-%d\tabc\t1\t0\t60\t1\t0\nW\t/w/core\t/w/core/.tinyops-wt/%d-apply\t\tabc\t1\t0\t60\t1\t0\n" % (rid, rid, rid)
        answer = {"clean": (1, "", "remote shell failed before producing results")}
        app._wt_run = lambda loc, script, timeout=90: (0, scan + "Z\tende\n", "") if "emit()" in script else answer["clean"]
        self.assertEqual(app.cleanup_tick(), ["DLP-9"])
        st = json.loads(app.store.kv_get("aufraeumen"))["DLP-9"]
        self.assertEqual((st["done"], st["removed"]), (False, 0))
        self.assertIn("2 nicht entfernt", st["errors"][0]["error"])
        s2 = json.loads(app.store.kv_get("aufraeumen"))
        s2["DLP-9"]["ts"] -= 3700
        app.store.kv_set("aufraeumen", json.dumps(s2))
        answer["clean"] = (0, "R\t/w/core/.tinyops-wt/%d\tok\tentfernt\nR\t/w/core/.tinyops-wt/%d-apply\tfail\tfatal: locked\n" % (rid, rid), "")
        app.cleanup_tick()
        st = json.loads(app.store.kv_get("aufraeumen"))["DLP-9"]
        self.assertEqual((st["done"], st["removed"], st["tries"]), (False, 1, 2))
        self.assertIn("fatal: locked", st["errors"][0]["error"])
        s2 = json.loads(app.store.kv_get("aufraeumen"))
        s2["DLP-9"]["ts"] -= 3700
        app.store.kv_set("aufraeumen", json.dumps(s2))
        answer["clean"] = (0, "R\t/w/core/.tinyops-wt/%d\tok\tentfernt\nR\t/w/core/.tinyops-wt/%d-apply\tkeep\t2 geänderte Dateien\n" % (rid, rid), "")
        app.cleanup_tick()
        st = json.loads(app.store.kv_get("aufraeumen"))["DLP-9"]
        self.assertEqual((st["done"], st["kept"][0]["why"]), (True, "2 geänderte Dateien"), "bleibt mit Grund: erledigt")

    def test_partial_scan_is_not_done(self):
        """Der Scan bricht nach der ersten Zeile ab (Exit 1): Ort mit Fehler, Versuch nicht erledigt (Review vom 18.12., Runde 3)."""
        app = InApp.real(self)
        app._cards = {"DLP-9": {"stage": "done"}}
        rid = app.agents.store.agent_run_add("a1", "DLP-9", 1, "f", "x")
        app.agents.store.agent_run_update(rid, status="fertig", mode="worktree")
        app._wt_locations = lambda: [{"id": "local", "name": "hier", "agents": [], "conn": None, "repos": {"/w/core": "/w/core", "/w/ui": "/w/ui"}}]
        line = "W\t/w/core\t/w/core/.tinyops-wt/%d\tagent/DLP-9-%d\tabc\t1\t0\t60\t1\t0\n" % (rid, rid)
        app._wt_run = lambda loc, script, timeout=90: ((1, line, "scan interrupted before second repository") if "emit()" in script
                                                        else (0, "R\t/w/core/.tinyops-wt/%d\tok\tentfernt\n" % rid, ""))
        loc = app.worktrees()["locations"][0]
        self.assertEqual((len(loc["items"]), loc["error"]), (1, "Einlesen unvollständig (Exit 1): scan interrupted before second repository"))
        app.cleanup_tick()
        st = json.loads(app.store.kv_get("aufraeumen"))["DLP-9"]
        self.assertEqual((st["done"], st["removed"], st["errors"][0]["where"]), (False, 1, "hier"))

    @unittest.skipUnless(shutil.which("git") and shutil.which("sh"), "braucht git und sh")
    def test_repo_scan_fails_inside_script(self):
        """`git worktree list` scheitert für ein Repo, das Skript endet mit Exit 0: Ort mit Fehler, nicht erledigt (Review vom 19.12.)."""
        d = Path(tempfile.mkdtemp())
        fake = d / "bin"
        fake.mkdir()
        (fake / "git").write_text('#!/bin/sh\ncase "$*" in *"worktree list"*) echo "fatal: kaputt" >&2; exit 128;; *rev-parse*) exit 0;; esac\nexit 0\n')
        (fake / "git").chmod(0o755)
        env = dict(os.environ, PATH="%s:%s" % (fake, os.environ.get("PATH", "")))
        r = subprocess.run(["sh", "-c", wtclean.scan_script(["/w/core"])], capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, 0, "der äussere Exit sagt nichts")
        self.assertEqual(wtclean.scan_errors(r.stdout), [("/w/core", "fatal: kaputt")])
        self.assertEqual(wtclean.parse_scan(r.stdout), ([], []))
        app = InApp.real(self)
        app._cards = {"DLP-9": {"stage": "done"}}
        rid = app.agents.store.agent_run_add("a1", "DLP-9", 1, "f", "x")
        app.agents.store.agent_run_update(rid, status="fertig", mode="worktree")
        app._wt_locations = lambda: [{"id": "local", "name": "hier", "agents": [], "conn": None, "repos": {"/w/core": "/w/core", "/w/ui": "/w/ui"}}]
        line = "W\t/w/ui\t/w/ui/.tinyops-wt/%d\tagent/DLP-9-%d\tabc\t1\t0\t60\t1\t0\n" % (rid, rid)
        app._wt_run = lambda loc, script, timeout=90: ((0, r.stdout + line, "") if "emit()" in script
                                                        else (0, "R\t/w/ui/.tinyops-wt/%d\tok\tentfernt\n" % rid, ""))
        loc = app.worktrees()["locations"][0]
        self.assertIn("1 Repos ohne Worktree-Liste (/w/core: fatal: kaputt)", loc["error"])
        app.cleanup_tick()
        st = json.loads(app.store.kv_get("aufraeumen"))["DLP-9"]
        self.assertEqual((st["done"], st["removed"]), (False, 1), "was eingelesen war, geht; der Versuch bleibt offen")

    @unittest.skipUnless(shutil.which("git") and shutil.which("sh"), "braucht git und sh")
    def test_unreadable_repo_and_failing_checks(self):
        """Review vom 19.12. (Runde 5): Ein vorhandenes, aber nicht lesbares Repo ist ein Fehler (E), ein fehlender Checkout nicht (N).
        Scheitert beim Entfernen eine Prüfung (status, rev-parse, for-each-ref), ist das fail, nie ein fachliches keep."""
        d = Path(tempfile.mkdtemp())
        (d / "da" / ".git").mkdir(parents=True)
        (d / "wt" / ".tinyops-wt" / "5").mkdir(parents=True)
        fake = d / "bin"
        fake.mkdir()
        (fake / "git").write_text('#!/bin/sh\necho "fatal: permission denied" >&2\nexit 128\n')
        (fake / "git").chmod(0o755)
        env = dict(os.environ, PATH="%s:%s" % (fake, os.environ.get("PATH", "")))
        out = subprocess.run(["sh", "-c", wtclean.scan_script([str(d / "da"), str(d / "fehlt")])], capture_output=True, text=True, env=env).stdout
        self.assertEqual(wtclean.scan_errors(out), [(str(d / "da"), "fatal: permission denied")])
        self.assertEqual(wtclean.parse_scan(out), ([], [str(d / "fehlt")]))
        p = str(d / "wt" / ".tinyops-wt" / "5")
        out = subprocess.run(["sh", "-c", wtclean.clean_script([(str(d / "wt"), p)])], capture_output=True, text=True, env=env).stdout
        self.assertEqual(wtclean.parse_clean(out), {p: {"ok": False, "fail": True, "msg": "git status: Exit 128"}})

    @unittest.skipUnless(shutil.which("git") and shutil.which("sh"), "braucht git und sh")
    def test_scan_check_fails_for_detached(self):
        """Review vom 19.12. (Runde 6): Scheitert im Scan for-each-ref bei einem detached Worktree, ist das ein Fehler des Orts,
        kein «Commit liegt auf keinem Branch»; der Versuch bleibt offen."""
        d = Path(tempfile.mkdtemp())
        wt_ = d / "repo" / ".tinyops-wt" / "7"
        wt_.mkdir(parents=True)
        (d / "repo" / ".git").mkdir()
        fake = d / "bin"
        fake.mkdir()
        (d / "wl.txt").write_text("worktree %s\nHEAD abc123\ndetached\n\n" % wt_)
        (fake / "git").write_text('#!/bin/sh\ncase "$*" in\n *rev-parse*) echo .git; exit 0;;\n *"worktree list"*) cat "$WL"; exit 0;;\n'
                                  ' *"status --porcelain"*) exit 0;;\n *for-each-ref*) echo "fatal: bad object" >&2; exit 128;;\nesac\nexit 0\n')
        (fake / "git").chmod(0o755)
        env = dict(os.environ, PATH="%s:%s" % (fake, os.environ.get("PATH", "")), WL=str(d / "wl.txt"))
        out = subprocess.run(["sh", "-c", wtclean.scan_script([str(d / "repo")])], capture_output=True, text=True, env=env).stdout
        rows, _ = wtclean.parse_scan(out)
        self.assertEqual(len(rows), 1)
        errs = wtclean.scan_errors(out)
        self.assertEqual(len(errs), 2, out)
        self.assertTrue(all("for-each-ref" in m and "Exit 128" in m for _, m in errs), errs)

    def test_truncated_scan_is_not_done(self):
        """Review vom 19.12. (Runde 10): Der SSH-Adapter kürzt lange Ausgaben ohne Fehler; ohne Abschlusszeile ist der Ort
        unvollständig und der Versuch bleibt offen, auch wenn eingelesene Worktrees schon entfernt werden."""
        app = InApp.real(self)
        app._cards = {"DLP-9": {"stage": "done"}}
        rid = app.agents.store.agent_run_add("a1", "DLP-9", 1, "f", "x")
        app.agents.store.agent_run_update(rid, status="fertig", mode="worktree")
        app._wt_locations = lambda: [{"id": "c1", "name": "Agenten-Rechner", "agents": [], "conn": None, "repos": {"/w/core": "/w/core"}}]
        line = "W\t/w/core\t/w/core/.tinyops-wt/%d\tagent/DLP-9-%d\tabc\t1\t0\t60\t1\t0\n" % (rid, rid)
        app._wt_run = lambda loc, script, timeout=90: ((0, line + "W\t/w/core\t/w/co", "") if "emit()" in script
                                                        else (0, "R\t/w/core/.tinyops-wt/%d\tok\tentfernt\n" % rid, ""))
        loc = app.worktrees()["locations"][0]
        self.assertTrue(loc["error"].startswith("Einlesen unvollständig: die Ausgabe kam nicht bis zum Ende an"), loc["error"])
        app.cleanup_tick()
        st = json.loads(app.store.kv_get("aufraeumen"))["DLP-9"]
        self.assertEqual((st["done"], st["removed"]), (False, 1))

    def test_more_than_one_batch(self):
        """Review vom 19.12. (Runde 9): Mehr Worktrees als in ein Paket passen: alle werden bearbeitet; worktrees_clean selbst
        meldet einen Überhang als unbestätigt statt ihn still wegzulassen."""
        app = InApp.real(self)
        app._cards = {"DLP-9": {"stage": "done"}}
        st = app.agents.store
        n = app.WT_BATCH + 1
        rids = []
        for _ in range(n):
            rid = st.agent_run_add("a1", "DLP-9", 1, "f", "x")
            st.agent_run_update(rid, status="fertig", mode="worktree")
            rids.append(rid)
        app._wt_locations = lambda: [{"id": "local", "name": "hier", "agents": [], "conn": None, "repos": {"/w/core": "/w/core"}}]
        scan = "".join("W\t/w/core\t/w/core/.tinyops-wt/%d\tagent/DLP-9-%d\tabc\t1\t0\t60\t1\t0\n" % (r, r) for r in rids)

        def run(loc, script, timeout=90):
            if "emit()" in script:
                return 0, scan + "Z\tende\n", ""
            return 0, "".join("R\t%s\tok\tentfernt\n" % ln.split(" ")[2] for ln in script.splitlines() if ln.startswith("clean ")), ""
        app._wt_run = run
        app.cleanup_tick()
        s2 = json.loads(app.store.kv_get("aufraeumen"))["DLP-9"]
        self.assertEqual((s2["done"], s2["removed"]), (True, n))
        app.worktrees()
        r = app.worktrees_clean({"loc": "local", "paths": ["/w/core/.tinyops-wt/%d" % x for x in rids]})
        self.assertEqual((r["removed"], r["failed"]), (app.WT_BATCH, ["/w/core/.tinyops-wt/%d" % rids[-1]]))

    def test_removal_waits_for_start_and_rechecks(self):
        """Review vom 19.12. (Runde 5, P1): Entfernen läuft unter der Sperre von agents.start und liest laufende Läufe neu;
        eine Fortsetzung, die seit dem Einlesen im Ordner gestartet ist, bleibt stehen (nicht erledigt)."""
        app = InApp.real(self)
        st = app.agents.store
        old = st.agent_run_add("a1", "DLP-9", 1, "f", "alt")
        st.agent_run_update(old, status="fertig", mode="worktree")
        other = st.agent_run_add("a1", "DLP-9", 1, "f", "zweiter")
        st.agent_run_update(other, status="fertig", mode="worktree")
        app._wt_locations = lambda: [{"id": "local", "name": "hier", "agents": [], "conn": None, "repos": {"/w/core": "/w/core"}}]
        scan = "".join("W\t/w/core\t/w/core/.tinyops-wt/%d\tagent/DLP-9-%d\tabc\t1\t0\t60\t1\t0\n" % (r, r) for r in (old, other))
        seen = {}

        def run(loc, script, timeout=90):
            if "emit()" in script:
                return 0, scan + "Z\tende\n", ""
            seen["locked"], seen["script"] = app.agents.lock._is_owned(), script
            return 0, "R\t/w/core/.tinyops-wt/%d\tok\tentfernt\n" % other, ""
        app._wt_run = run
        app.worktrees()
        new = st.agent_run_add("a1", "DLP-9", 1, "f", "Fortsetzung")             # startet nach dem Einlesen im Ordner des alten Laufs
        st.agent_run_update(new, status="läuft", mode="worktree", wt="/w/core/.tinyops-wt/%d" % old)
        r = app.worktrees_clean({"loc": "local", "paths": ["/w/core/.tinyops-wt/%d" % old, "/w/core/.tinyops-wt/%d" % other]})
        self.assertTrue(seen["locked"], "das Skript läuft unter agents.lock")
        calls = [ln for ln in seen["script"].splitlines() if ln.startswith("clean ")]
        self.assertEqual(calls, ["clean /w/core /w/core/.tinyops-wt/%d" % other], "der belegte Ordner geht gar nicht erst ans Skript")
        self.assertEqual((r["removed"], r["failed"]), (1, ["/w/core/.tinyops-wt/%d" % old]))
        self.assertIn("ein laufender Lauf arbeitet darin", [k["why"] for k in r["kept"]])

    def test_real_scan_protects_continuation(self):
        """worktrees() selbst: der Ordner eines fertigen Laufs, in dem eine Fortsetzung läuft, kann nicht weg."""
        app = InApp.real(self)
        st = app.agents.store
        old = st.agent_run_add("a1", "DLP-9", 1, "f", "alt")
        st.agent_run_update(old, status="fertig", mode="worktree", wt="")
        new = st.agent_run_add("a1", "DLP-9", 1, "f", "neu")
        st.agent_run_update(new, status="läuft", mode="worktree", wt="/w/core/.tinyops-wt/%d" % old)
        app._wt_locations = lambda: [{"id": "local", "name": "hier", "agents": [], "conn": None, "repos": {"/w/core": "/w/core"}}]
        app._wt_run = lambda loc, script, timeout=90: (0, "W\t/w/core\t/w/core/.tinyops-wt/%d\tagent/DLP-9-%d\tabc\t1\t0\t60\t1\t0\n" % (old, old), "")
        w = app.worktrees()["locations"][0]["items"][0]
        self.assertEqual((w["can"], w["why"]), (False, "ein laufender Lauf arbeitet darin"))

    @staticmethod
    def real(tc):
        d = Path(tempfile.mkdtemp())
        c = server.load_config(None)
        c.update(data_dir=str(d / "data"), projects=[{"id": 1, "name": "core"}], connections=[],
                 agents=[{"id": "a1", "name": "Qwen", "kind": "goose", "model": "qwen3", "cloud": False, "connection": "local", "workspace_root": str(d / "ws")}])
        return server.App(c, False, {}, d / "config.json", watchdog=False)

    def test_scan_breaks(self):
        def boom():
            raise OSError("sh fehlt")
        self.app.worktrees = boom
        self.assertEqual(self.app.cleanup_tick(), ["DLP-7"])
        st = json.loads(self.app.store.kv_get("aufraeumen"))["DLP-7"]
        self.assertEqual((st["done"], st["tries"], st["errors"][0]["where"]), (False, 1, "Einlesen"))
        self.assertEqual(self.cleaned, [])

    def test_nothing_without_done(self):
        self.app._cards = {"DLP-8": {"stage": "impl"}}
        self.assertEqual(self.app.cleanup_tick(), [])
        self.assertEqual((self.scans, self.cleaned), (0, []), "ohne fertige Aufgabe kein Scan")


class Wiring(unittest.TestCase):
    def test_ui_routes_watchdog(self):
        js = ui.source(ROOT)
        for s in ("function wBranchMap(", "data-bmkey", "/api/branchmap?task=", "data-bmfresh", "wAblauf(cur) + wBranchMap(cur)"):
            self.assertIn(s, js)
        self.assertIn('("GET", "/api/branchmap")', (ROOT / "routes.py").read_text(encoding="utf-8"))
        self.assertIn("self.cleanup_tick()", (ROOT / "server.py").read_text(encoding="utf-8"))
        self.assertIn("Klick öffnet sie in der Mitte", js, "Feinschliff: Zeile links sagt, was ein Klick tut")
        self.assertIn("wird nicht geladen, Maven nimmt das Release", js, "Feinschliff: Rückmeldung bei «nicht laden»")


if __name__ == "__main__":
    unittest.main()
