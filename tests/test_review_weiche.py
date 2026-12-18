"""2026.51.4 (Wunsch vom 16.12.): Review-Aufgaben in der Weiche mit eigenen Schritten, Vorprüfung im Ablauf, Review ohne geklontes
Repository nur über die GitLab-API, Testen von Hand mit einem Klick vorbereitet."""
import io
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("TINYOPS_HOME", tempfile.mkdtemp())
import ablauf  # noqa: E402
import agent_scripts  # noqa: E402
import mrfiles  # noqa: E402
import server  # noqa: E402
from common import UserError  # noqa: E402

CHANGES = [{"old_path": "src/A.java", "new_path": "src/A.java", "diff": "@@ -1 +1 @@\n-a\n+b\n"},
           {"old_path": "src/New.java", "new_path": "src/New.java", "diff": "@@ -0,0 +1 @@\n+neu\n", "new_file": True},
           {"old_path": "src/Old.java", "new_path": "src/Old.java", "diff": "@@ -1 +0,0 @@\n-weg\n", "deleted_file": True},
           {"old_path": "img/x.png", "new_path": "img/x.png", "diff": "Binary"},
           {"old_path": "doc/a.md", "new_path": "doc/b.md", "diff": "", "renamed_file": True},
           {"old_path": "../../etc/passwd", "new_path": "../../etc/passwd", "diff": "x"}]
FILES = {"src/A.java": b"class A { b }\n", "src/New.java": b"neu\n", "img/x.png": b"\x89PNG\0\0", "doc/b.md": b"x" * (mrfiles.MAX_FILE + 1),
         "../../etc/passwd": b"root"}


def names(blob):
    with tarfile.open(fileobj=io.BytesIO(blob), mode="r:gz") as tf:
        return {m.name: tf.extractfile(m).read() for m in tf.getmembers()}


class Pack(unittest.TestCase):
    def test_diff_changes_and_files(self):
        blob, info = mrfiles.build(CHANGES, FILES.get)
        got = names(blob)
        self.assertEqual(sorted(k for k in got if k.startswith("files/")), ["files/src/A.java", "files/src/New.java"])
        self.assertIn(b"diff --git a/src/A.java b/src/A.java", got["MR.diff"])
        self.assertIn(b"+++ /dev/null", got["MR.diff"])                       # gelöscht
        ch = got["CHANGES.txt"].decode()
        self.assertIn("umbenannt von doc/a.md", ch)
        self.assertIn("img/x.png (binär)", ch)
        self.assertIn("doc/b.md (grösser als", ch)
        self.assertEqual((info["files"], info["changed"]), (2, 6))
        self.assertNotIn("files/../../etc/passwd", got)                     # kein Pfad aus dem Ordner hinaus

    def test_only_released_paths_in_export_mode(self):
        blob, info = mrfiles.build(CHANGES, FILES.get, paths=["src"])
        got = names(blob)
        self.assertEqual(sorted(k for k in got if k.startswith("files/")), ["files/src/A.java", "files/src/New.java"])
        self.assertNotIn(b"doc/", got["MR.diff"])
        self.assertEqual(info["hidden"], 3)
        self.assertIn("ausserhalb der freigegebenen Pfade", got["CHANGES.txt"].decode())

    def test_rename_across_released_paths(self):
        """Review vom 18.12.: Umbenennung über die Grenze der Freigabe – nur die freigegebene Seite, kein Diff, kein fremder Pfad."""
        ch = [{"old_path": "private/key.txt", "new_path": "src/key.txt", "diff": "@@ -1 +1 @@\n-SECRET=1\n+x\n", "renamed_file": True},
              {"old_path": "src/a.txt", "new_path": "private/b.txt", "diff": "@@ -1 +1 @@\n-a\n+GEHEIM\n", "renamed_file": True},
              {"old_path": "private/c", "new_path": "private/d", "diff": "-z\n", "renamed_file": True}]
        fetched = []
        blob, info = mrfiles.build(ch, lambda p: fetched.append(p) or b"x\n", paths=["src"])
        got = names(blob)
        everything = b"".join(got.values())
        for leak in (b"SECRET", b"GEHEIM", b"private/"):
            self.assertNotIn(leak, everything)
        self.assertEqual(sorted(k for k in got if k.startswith("files/")), ["files/src/key.txt"])
        self.assertEqual(fetched, ["src/key.txt"])
        ch_txt = got["CHANGES.txt"].decode()
        self.assertIn("src/key.txt  (aus einem nicht freigegebenen Pfad verschoben)", ch_txt)
        self.assertIn("src/a.txt  (an einen nicht freigegebenen Pfad verschoben)", ch_txt)
        self.assertEqual((info["changed"], info["hidden"]), (2, 1))
        blob, _ = mrfiles.build(ch, lambda p: b"x\n")                                          # ohne Freigabeliste: wie bisher
        self.assertIn(b"SECRET", names(blob)["MR.diff"])

    @unittest.skipUnless(shutil.which("sh") and shutil.which("base64") and shutil.which("tar"), "sh, base64 oder tar fehlt")
    def test_prepare_script_unpacks_on_the_agent(self):
        blob, _ = mrfiles.build(CHANGES[:2], FILES.get)
        root, rd = Path(tempfile.mkdtemp()), Path(tempfile.mkdtemp())
        sc = agent_scripts.api_prepare_script("'%s'" % root, 7) + 'echo "WD=$WD"\n'
        self.assertNotIn(mrfiles.b64(blob)[:40], sc)                                          # der Stand kommt über stdin, nicht im Skript
        r = subprocess.run(["sh", "-c", 'R="%s"; ID=7; ' % rd + sc], capture_output=True, text=True, input=mrfiles.b64(blob))
        self.assertEqual(r.returncode, 0, r.stderr)
        wd = Path(r.stdout.strip().split("WD=")[-1])
        self.assertEqual((wd / "files" / "src" / "A.java").read_text(), "class A { b }\n")
        self.assertTrue((wd / "MR.diff").is_file())
        self.assertFalse((rd / "7.mr.b64").exists())
        self.assertIn("rm -rf", agent_scripts.cleanup_script("api", "'r'", str(wd), 7))
        r = subprocess.run(["sh", "-c", 'R="%s"; ID=8; ' % rd + agent_scripts.api_prepare_script("'%s'" % root, 8)], capture_output=True, text=True,
                           input="kein base64")
        self.assertEqual(r.returncode, 49)
        self.assertIn("nicht auspacken", agent_scripts.ISO_ERR[49])
        self.assertIn("nicht mehr da", agent_scripts.ISO_ERR[47])                             # Weiterführen behält seine Meldung


class Api(unittest.TestCase):
    """Review starten ohne Repository beim Agenten: Stand über die API, eigene Vorlage, Modus api."""
    def setUp(self):
        d = Path(tempfile.mkdtemp())
        c = server.load_config(None)
        c.update(data_dir=str(d / "data"), projects=[{"id": 1, "name": "dlp-core", "data_class": "internal"}], connections=[],
                 agents=[{"id": "lokal", "name": "Qwen", "kind": "goose", "model": "qwen3", "cloud": False, "connection": "local", "workspace_root": str(d / "ws")},
                         {"id": "shared", "name": "Alt", "kind": "goose", "model": "qwen3", "cloud": False, "connection": "local", "workspace_root": str(d / "ws"), "isolation": "shared"}])
        self.app = app = server.App(c, False, {}, d / "config.json", watchdog=False)
        self.mr = {"host": "gitlab", "project_id": 1, "iid": 9, "branch": "feature/DLP-7", "title": "Export", "sha": "c0ffee1234567890", "keys": [], "url": "u"}
        app._find_mr = lambda host, pid, iid: self.mr if (pid, iid) == (1, 9) else None
        self.fetched, self.calls, self.heads = [], [], ["c0ffee1234567890"]

        class C:
            def mr_detail(s, pid, iid): return {"description": "", "target_branch": "develop"}
            def mr_changes(s, pid, iid): self.calls.append("diffs"); return CHANGES[:2]
            def mr(s, pid, iid): self.calls.append("mr"); return {"sha": self.heads.pop(0) if len(self.heads) > 1 else self.heads[0]}
            def file_at(s, pid, path, ref): self.fetched.append((path, ref)); return FILES.get(path)
        app.client = C()
        app.ticket_brief = lambda key, title="": None
        self.started = []
        app.agents.start = lambda rid, prompt, pid=None, branch=None, phase="develop", **k: self.started.append((rid, prompt, k.get("files")))

    def test_auto_without_repo_goes_over_api(self):
        out = self.app.review_start({"host": "gitlab", "project_id": 1, "iid": 9, "agent": "lokal"})     # Repo fehlt beim Agenten
        rid, prompt, files = self.started[0]
        self.assertTrue(out["api"])
        self.assertIn("ohne Repository", prompt)
        self.assertIn("2 von 2 geänderten Dateien", prompt)
        self.assertIn("tinyops-manual", prompt)
        self.assertEqual(names(__import__("base64").b64decode(files))["files/src/A.java"], FILES["src/A.java"])
        self.assertEqual({r for _, r in self.fetched}, {"c0ffee1234567890"})                     # genau der Stand des MR
        mr = json.loads(self.app.store.agent_run(rid)["mr"])
        self.assertEqual((mr["api"], mr["files"]), (True, 2))

    def test_diff_and_files_from_one_head(self):
        """Review vom 18.12.: Diffs und Dateien aus demselben Commit, auch wenn der Abgleich einen älteren Stand kennt."""
        self.heads[:] = ["beef000000000000"]                                                    # nachgeschoben seit dem Abgleich
        rid = self.app.review_start({"host": "gitlab", "project_id": 1, "iid": 9, "agent": "lokal", "api": True})["id"]
        self.assertEqual({r for _, r in self.fetched}, {"beef000000000000"})
        self.assertEqual(json.loads(self.app.store.agent_run(rid)["mr"])["sha"], "beef000000000000")
        self.assertIn("beef000000000000", self.started[-1][1])                                  # der Prompt nennt diesen Stand
        self.assertEqual(self.calls[:3], ["mr", "diffs", "mr"])

    def test_push_during_fetch_retries_then_gives_up(self):
        self.heads[:] = ["aaaa", "bbbb", "bbbb", "bbbb"]                                         # Push zwischen Head und Diffs: einmal neu
        self.app.review_start({"host": "gitlab", "project_id": 1, "iid": 9, "agent": "lokal", "api": True})
        self.assertEqual({r for _, r in self.fetched}, {"bbbb"})
        self.heads[:] = ["1", "2", "3", "4", "5"]                                                # bleibt in Bewegung: sagen, nicht raten
        with self.assertRaisesRegex(UserError, "ändert sich gerade"):
            self.app.review_start({"host": "gitlab", "project_id": 1, "iid": 9, "agent": "lokal", "api": True})

    def test_choice_and_shared_agent(self):
        self.app.review_start({"host": "gitlab", "project_id": 1, "iid": 9, "agent": "lokal", "api": False})
        self.assertIsNone(self.started[-1][2])                                                    # Worktree erzwungen
        rows = {r["id"]: r for r in self.app.review_options({"host": "gitlab", "project_id": 1, "iid": 9})["agents"]}
        self.assertEqual((rows["shared"]["ok"], rows["shared"]["api"]), (True, True))             # früher: «arbeitet nicht in einem eigenen Worktree»
        self.app.review_start({"host": "gitlab", "project_id": 1, "iid": 9, "agent": "shared"})
        self.assertIsNotNone(self.started[-1][2])
        n, runs = len(self.started), len(self.app.agents.store.agent_runs(limit=400))             # Review vom 18.12.: kein Review im gemeinsamen Ordner
        with self.assertRaisesRegex(UserError, "nicht in einem eigenen Worktree"):
            self.app.review_start({"host": "gitlab", "project_id": 1, "iid": 9, "agent": "shared", "api": False})
        self.assertEqual((len(self.started), len(self.app.agents.store.agent_runs(limit=400))), (n, runs))

    def test_no_changes_is_said(self):
        self.app.client.mr_changes = lambda pid, iid: []
        with self.assertRaisesRegex(UserError, "keine Änderungen"):
            self.app.review_start({"host": "gitlab", "project_id": 1, "iid": 9, "agent": "lokal", "api": True})

    def test_api_mode_start_unpacks_and_cleans(self):
        if not (shutil.which("sh") and shutil.which("base64")):
            self.skipTest("sh oder base64 fehlt")
        svc = self.app.agents
        del self.app.agents.start                                                                # die echte Methode
        svc._local_start = lambda a, rid, wd, prompt, sess=None: None
        rid = svc.assign("lokal", "rv-1", 1, "feature/DLP-7", "t")
        blob, _ = mrfiles.build(CHANGES[:1], FILES.get)
        svc.start(rid, "P", 1, "feature/DLP-7", phase="review", files=mrfiles.b64(blob))
        r = svc.store.agent_run(rid)
        self.assertEqual((r["mode"], r["out_branch"]), ("api", ""))
        self.assertTrue((Path(r["wt"]) / "files" / "src" / "A.java").is_file())

    def test_api_mode_large_pack_goes_over_stdin(self):
        """Review vom 18.12.: ein Stand über 128 kB passte nicht als Argument von sh -c (Argument list too long)."""
        if not (shutil.which("sh") and shutil.which("base64") and shutil.which("tar")):
            self.skipTest("sh, base64 oder tar fehlt")
        svc = self.app.agents
        del self.app.agents.start
        svc._local_start = lambda a, rid, wd, prompt, sess=None: None
        big = os.urandom(150_000).hex().encode()[:mrfiles.MAX_FILE - 1]                         # wenig komprimierbar, unter MAX_FILE
        blob, info = mrfiles.build([{"old_path": "src/Big.txt", "new_path": "src/Big.txt", "diff": "", "new_file": True}], {"src/Big.txt": big}.get)
        self.assertEqual(info["files"], 1)
        self.assertGreater(len(mrfiles.b64(blob)), 200_000)
        rid = svc.assign("lokal", "rv-2", 1, "feature/DLP-7", "t")
        svc.start(rid, "P", 1, "feature/DLP-7", phase="review", files=mrfiles.b64(blob))
        self.assertEqual((Path(svc.store.agent_run(rid)["wt"]) / "files" / "src" / "Big.txt").read_bytes(), big)

    def test_prepare_start_error_is_an_agent_error(self):
        import agents
        from unittest import mock
        with mock.patch("subprocess.run", side_effect=OSError(7, "Argument list too long")):
            with self.assertRaisesRegex(agents.AgentError, "Vorbereitung liess sich nicht starten"):
                self.app.agents._sh(self.app.agents.agent("lokal"), None, "true", 1)

    def test_review_manual_steps_are_shown(self):
        svc = self.app.agents
        rid = svc.assign("lokal", "rv-1", 1, "b", "t")
        svc.store.agent_run_update(rid, phase="review", status="fertig", msteps=json.dumps([{"step": "Speichern ohne Adresse", "expect": "Meldung"}]))
        man = [x for x in svc.run_view(svc.store.agent_run(rid))["manual"] if x["kind"] == "test"]
        self.assertEqual(man[0]["step"], "Speichern ohne Adresse")


class Flow(unittest.TestCase):
    def R(self, i, status="fertig", sha="c0ffee12", **kw):
        return dict({"id": i, "agent": "r", "phase": "review", "status": status, "active": status == "läuft", "sha": sha, "findings": 0, "open": [], "gate": "", "parent": ""}, **kw)

    def test_decide_review(self):
        roles, now = {"review": ["r"]}, {"sha": "c0ffee1234567890", "waiting": False}
        self.assertEqual(ablauf.decide_review({}, [], {}, now)["who"], "du")
        s = ablauf.decide_review(roles, [], {}, now)
        self.assertEqual((s["do"], s["role"]), ("start", "review"))
        self.assertEqual(ablauf.decide_review(roles, [self.R(1, "läuft")], {}, now)["who"], "agent")
        s = ablauf.decide_review(roles, [self.R(1)], {}, now)
        self.assertEqual((s["do"], s["who"]), ("wait", "du"))
        self.assertIn("Befunde sichten", s["why"])
        s = ablauf.decide_review(roles, [self.R(1, sha="aaaa")], {}, now)                     # nachgeschoben: neu vorprüfen
        self.assertEqual((s["do"], s["after"]), ("start", 1))
        self.assertEqual(ablauf.decide_review(roles, [], {}, {"sha": "x", "waiting": True})["who"], "other")
        self.assertEqual(ablauf.decide_review(roles, [self.R(1, "fehlgeschlagen")], {}, now)["do"], "stop")

    def test_tick_starts_review_once_and_stops_on_error(self):
        kv, log, calls = type("K", (), {"d": {}, "kv_get": lambda s, k: s.d.get(k), "kv_set": lambda s, k, v: s.d.__setitem__(k, v)})(), [], []
        audit = lambda *a, **k: log.append(a[0])
        ablauf.set_on(kv, {"task": "rv:1", "on": True, "kind": "review", "project_id": 1, "iid": 9, "api": True}, audit)
        st = ablauf.load(kv)["rv:1"]
        self.assertEqual((st["kind"], st["iid"], st["api"]), ("review", 9, True))
        runs = []
        ops = {"review": lambda task, st: calls.append(task) or runs.append(self.R(5, "läuft", sha="c0ffee12")) or 5}
        now = lambda task, st: {"sha": "c0ffee1234567890", "waiting": False}
        crew = {"rv:1": {"review": ["r"]}}
        ablauf.tick(kv, crew, lambda t: runs, ops, audit, now_of=now)
        ablauf.tick(kv, crew, lambda t: runs, ops, audit, now_of=now)
        self.assertEqual(calls, ["rv:1"])
        ops["review"] = lambda task, st: (_ for _ in ()).throw(UserError("Kein freier Reviewer"))
        runs[:] = [self.R(5, sha="old")]
        ablauf.tick(kv, crew, lambda t: runs, ops, audit, now_of=now)
        self.assertIn("Kein freier Reviewer", ablauf.load(kv)["rv:1"]["stop"])
        self.assertEqual(ablauf.tick(kv, crew, lambda t: runs, ops, audit, now_of=now), [])    # angehalten bis «Weiter»
        with self.assertRaisesRegex(UserError, "Projekt und MR"):
            ablauf.set_on(kv, {"task": "rv:2", "kind": "review"}, audit)

    def test_review_now_rule(self):
        """Review vom 18.12.: die Warteregel steht im Fachbereich und braucht nur den Ausschnitt des MR."""
        self.assertEqual(ablauf.review_now({"sha": "abc", "draft": False, "my_review": ""}), {"sha": "abc", "waiting": False})
        for mr in ({"sha": "abc", "draft": True}, {"sha": "abc", "my_review": "approved"}, {"sha": "abc", "my_review": "requested_changes"},
                   {"sha": "abc", "my_review": "reviewed"}):
            self.assertTrue(ablauf.review_now(mr)["waiting"], mr)
        self.assertFalse(ablauf.review_now({"sha": "abc", "my_review": "unreviewed"})["waiting"])
        gone = ablauf.review_now(None)
        self.assertEqual((gone["waiting"], gone["gone"]), (True, True))
        s = ablauf.decide_review({"review": ["r"]}, [], {}, gone)
        self.assertEqual((s["do"], s["who"]), ("wait", "other"))
        self.assertIn("nicht mehr in deinen Listen", s["why"])

    def test_tick_survives_error_in_one_task(self):
        """Review vom 18.12.: wirft das Entscheiden für eine Aufgabe, laufen die anderen weiter; die eine wird angehalten."""
        kv, log, calls = type("K", (), {"d": {}, "kv_get": lambda s, k: s.d.get(k), "kv_set": lambda s, k, v: s.d.__setitem__(k, v)})(), [], []
        audit = lambda *a, **k: log.append(a[0])
        for t, iid in (("rv:1", 1), ("rv:2", 2)):
            ablauf.set_on(kv, {"task": t, "on": True, "kind": "review", "project_id": 1, "iid": iid}, audit)

        def runs_of(task):
            if task == "rv:1":
                raise UserError("Diesen MR kenne ich nicht (mehr).")
            return []
        ops = {"review": lambda task, st: calls.append(task) or 7}
        did = ablauf.tick(kv, {"rv:1": {"review": ["r"]}, "rv:2": {"review": ["r"]}}, runs_of, ops, audit,
                          now_of=lambda task, st: {"sha": "abc", "waiting": False})
        self.assertEqual(calls, ["rv:2"])
        self.assertEqual([d["task"] for d in did], ["rv:1", "rv:2"])
        self.assertIn("kenne ich nicht", ablauf.load(kv)["rv:1"]["stop"])


class InApp(unittest.TestCase):
    def test_now_from_cache_and_review_op(self):
        d = Path(tempfile.mkdtemp())
        c = server.load_config(None)
        c.update(data_dir=str(d / "data"), projects=[{"id": 1, "name": "p", "data_class": "internal"}], connections=[],
                 agents=[{"id": "r", "name": "R", "kind": "goose", "model": "q", "cloud": False, "connection": "local", "workspace_root": str(d)}])
        app = server.App(c, False, {}, d / "config.json", watchdog=False)
        it = {"iid": 9, "project_id": 1, "sha": "abc", "my_review": "", "draft": False, "kind": "review", "branch": "b", "title": "t", "host": "gitlab"}
        app.cache = {"review": [it]}
        self.assertEqual(app._ablauf_now("rv:1", {"project_id": 1, "iid": 9}), {"sha": "abc", "waiting": False})
        it["my_review"] = "approved"
        self.assertTrue(app._ablauf_now("rv:1", {"project_id": 1, "iid": 9})["waiting"])
        self.assertTrue(app._ablauf_now("rv:1", {"project_id": 1, "iid": 8})["waiting"])          # nicht in der Liste: nichts starten
        # Review vom 18.12.: MR verschwindet aus dem Cache – der Tick läuft durch, die Aufgabe wartet, nichts startet
        app.crew_set({"task": "rv:9", "roles": {"review": ["r"]}})
        app.ablauf_set({"task": "rv:9", "on": True, "kind": "review", "project_id": 1, "iid": 8})
        started = []
        app.review_start = lambda b: started.append(b) or {"id": 4}
        self.assertEqual(app.ablauf_tick(), [])
        self.assertEqual(started, [])
        self.assertIn("nicht mehr in deinen Listen", app.ablauf_view()["ablauf"]["rv:9"]["next"]["why"])
        app.ablauf_set({"task": "rv:9", "on": False})
        app.crew_set({"task": "rv:1", "roles": {"review": ["r"]}})
        got = {}
        app.review_start = lambda b: got.update(b) or {"id": 3}
        self.assertEqual(app._ablauf_review("rv:1", {"project_id": 1, "iid": 9, "key": "", "api": True}), 3)
        self.assertEqual((got["agent"], got["iid"], got["api"]), ("r", 9, True))


class Page(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "node fehlt")
    def test_review_steps_and_howto(self):
        harness = r"""
const fs = require('fs'), vm = require('vm');
const ctx = { LS: { get: (k, d) => d, set() {} }, document: { addEventListener() {}, querySelector: () => null }, esc: s => String(s ?? ''), ic: n => '',
  state: { flow: { phases: [] } }, view: 'weiche', FXID: null, matchMedia: () => ({ matches: false }), UNI: { items: [] }, post: () => new Promise(() => {}) };
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(process.argv[1], 'utf8') + ';this.wRvSteps=wRvSteps;this.wRvDecision=wRvDecision;this.setCREW=v=>{CREW=v};this.WRV=WRV;this.wRvPut=wRvPut;this.wRvForget=wRvForget;', ctx);
const m = { project_id: 1, iid: 9, sha: 'c0ffee1234', url: 'u', title: 't' }, runs = [];
ctx.rvMr = () => m; ctx.AG = () => ({ runs, agents: [] }); ctx.uniIdeBtns = () => 'IDE';
const e = { id: 'rv:1', t: 'review', r: { waiting: false, status: 'Wartet auf dein Review' }, d: { next: {} } };
const now = () => { const s = ctx.wRvSteps(e); return s.find(x => x.state === 'now').id + '|' + s.map(x => x.id).join(','); };
const o = {};
ctx.setCREW({}); o.a = now(); o.ha = ctx.wRvDecision(e).includes('Zuerst unten einen Agenten');
ctx.setCREW({ 'rv:1': { review: ['r'] } }); o.hb = ctx.wRvDecision(e).includes('data-wgo="review"');
runs.push({ id: 3, agent_name: 'R', status: 'läuft', active: true, mr: { iid: 9, project_id: 1, sha: 'c0ffee1234', api: true }, findings: [], manual: [] });
o.c = now(); o.hc = ctx.wRvDecision(e).includes('über die API');
Object.assign(runs[0], { status: 'fertig', active: false, findings: [{ severity: 'hoch' }], manual: [{ kind: 'test', i: 0, step: 's', done: false }] });
ctx.WRV['1:9'] = { sig: '3fertig', d: { drafts: 0 } };
o.d = now(); o.hd = ctx.wRvDecision(e).includes('data-rvfx');
ctx.WRV['1:9'].d.drafts = 2; o.e = now(); o.he = ctx.wRvDecision(e).includes('data-wrvtest');
runs[0].manual[0].done = true; o.f = now(); o.hf = ctx.wRvDecision(e).includes('In GitLab entscheiden');
e.r.waiting = true; o.g = now();
m.sha = 'beef'; e.r.waiting = false; o.h = now(); o.hh = ctx.wRvDecision(e).includes('Neuen Stand vorprüfen');
// Review vom 18.12.: Entwürfe angelegt, Lauf und Status unverändert – der Review-Kasten reicht den Stand weiter, ohne Neuladen
m.sha = 'c0ffee1234'; runs[0].manual[0].done = false; ctx.view = 'x'; ctx.WRV['1:9'] = { sig: '3fertig', d: { drafts: 0 } };
o.i = now(); ctx.wRvPut('1:9', { drafts: 3 }); o.j = now();
let posted = 0; ctx.post = () => { posted++; return new Promise(() => {}); };
ctx.wRvForget('1:9'); now(); o.refetch = posted === 1 && ctx.WRV['1:9'].busy === true;
ctx.wRvPut('1:9', { error: 'x' }); o.keepsOnError = ctx.WRV['1:9'].busy === true;
console.log(JSON.stringify(o));
"""
        r = subprocess.run(["node", "-e", harness, str(ROOT / "static" / "js" / "weiche.js")], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        o = json.loads(r.stdout)
        L = "look,pre,sift,test,decide,author"
        self.assertEqual((o["a"], o["c"], o["d"], o["e"], o["f"], o["g"]),
                         ("pre|look,pre,sift,decide,author", "pre|look,pre,sift,decide,author", "sift|" + L, "test|" + L, "decide|" + L, "author|" + L))
        self.assertEqual(o["h"], "pre|look,pre,sift,decide,author")                              # nachgeschoben: Vorprüfung gilt nicht mehr
        self.assertTrue(all(o[k] for k in ("ha", "hb", "hc", "hd", "he", "hf", "hh")), o)
        self.assertEqual((o["i"], o["j"]), ("sift|" + L, "test|" + L))                          # Entwürfe angelegt: weiter zum Testen
        self.assertTrue(o["refetch"] and o["keepsOnError"], o)
        src = (ROOT / "static" / "js" / "review.js").read_text(encoding="utf-8")
        self.assertIn("wRvPut(k, d)", src)                                                       # der Kasten reicht seinen Stand weiter
        self.assertIn("wRvForget(RV.k)", src)                                                    # und nach «Als Entwürfe anlegen» neu holen


if __name__ == "__main__":
    unittest.main()
