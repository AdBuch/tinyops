"""0.46: Eigene Namen für Aufgaben (Wunsch vom 30.11.: «mehr Ordnung auf der Übersicht») und Worktrees aufräumen,
lokal und auf den Agenten-Rechnern (Wunsch vom 25.11.). Mit echtem git."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("TINYOPS_HOME", tempfile.mkdtemp())
import agent_scripts  # noqa: E402
import server  # noqa: E402
import ui  # noqa: E402
import wtclean  # noqa: E402


def git(cwd, *a):
    return subprocess.run(["git", "-c", "user.name=T", "-c", "user.email=t@x", "-c", "init.defaultBranch=main"] + list(a), cwd=str(cwd),
                          check=True, capture_output=True, text=True).stdout.strip()


class Names(unittest.TestCase):
    def setUp(self):
        d = Path(tempfile.mkdtemp())
        c = server.load_config(None)
        c.update(data_dir=str(d / "data"))
        self.app = server.App(c, False, {}, d / "config.json", watchdog=False)

    def test_set_show_clear(self):
        r = self.app.flow_action("name", {"id": "DLP-103", "name": "  Labelo-Client   umbauen "})
        self.assertEqual(r, {"id": "DLP-103", "name": "Labelo-Client umbauen"})
        self.app.flow_action("name", {"id": "rv:gitlab:1:9", "name": "Export von Mara"})
        self.assertEqual(self.app.store.names(), {"DLP-103": "Labelo-Client umbauen", "rv:gitlab:1:9": "Export von Mara"})
        self.app.flow_action("name", {"id": "DLP-103", "name": ""})
        self.assertEqual(self.app.store.names(), {"rv:gitlab:1:9": "Export von Mara"})
        with self.assertRaises(server.UserError):
            self.app.flow_action("name", {"id": "DLP-1", "name": "x" * 81})
        with self.assertRaises(server.UserError):
            self.app.flow_action("name", {"name": "ohne id"})
        self.assertEqual(sum(1 for e in self.app.audit_log.export() if e["action"] == "flow.name" and e["ok"]), 3)

    def test_overview_carries_names(self):
        d = Path(tempfile.mkdtemp())
        c = server.load_config(None)
        c.update(data_dir=str(d / "data"))
        app = server.App(c, True, {}, d / "config.json", watchdog=False)          # Demo: eine Übersicht mit Karten
        app.flow_action("name", {"id": "DLP-103", "name": "Kurz"})
        self.assertEqual(app.overview().get("names"), {"DLP-103": "Kurz"})

    def test_ui(self):
        js = ui.source(ROOT)
        for s in ("function nameOf(id)", "function eOrig(e)", "return nameOf(e.id) || eOrig(e)", "data-fxname", "/api/flow/name",
                  "nameOf(c.id) || c.title", 'class="forig"', 'class="horig"'):
            self.assertIn(s, js)


@unittest.skipUnless(shutil.which("git") and shutil.which("sh"), "git und sh nötig")
class Worktrees(unittest.TestCase):
    def setUp(self):
        self.d = d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, d, True)
        ws = d / "ws"
        self.repo = repo = ws / "dlp-core"
        repo.mkdir(parents=True)
        git(repo, "init", "-q")
        (repo / "a.txt").write_text("a\n")
        git(repo, "add", "-A")
        git(repo, "commit", "-qm", "eins")
        wt = ws / ".tinyops-wt"
        self.p = {k: str(wt / k) for k in ("7", "8", "9", "11", "dlp-core-mr3-abcdef12")}
        git(repo, "worktree", "add", "-q", "-b", "agent/dlp-1-7", self.p["7"])          # sauber, Branch: kann weg
        git(repo, "worktree", "add", "-q", "-b", "agent/dlp-1-8", self.p["8"])          # geändert: bleibt
        Path(self.p["8"], "a.txt").write_text("geändert\n")
        git(repo, "worktree", "add", "-q", "--detach", self.p["9"])                      # losgelöst, Commit nur dort: bleibt
        Path(self.p["9"], "b.txt").write_text("b\n")
        git(self.p["9"], "add", "-A")
        git(self.p["9"], "commit", "-qm", "nur hier")
        git(repo, "worktree", "add", "-q", "--detach", self.p["dlp-core-mr3-abcdef12"])  # IntelliJ: losgelöst auf main, kann weg
        git(repo, "worktree", "add", "-q", "-b", "agent/dlp-1-11", self.p["11"])        # läuft noch: bleibt
        git(repo, "worktree", "add", "-q", "-b", "fremd", str(d / "eigener-worktree"))   # nicht von tinyops: erscheint nicht
        git(repo, "worktree", "add", "-q", "-b", "agent/weg-12", str(wt / "12"))        # Ordner weg: nur der Eintrag
        shutil.rmtree(wt / "12")
        c = server.load_config(None)
        c.update(data_dir=str(d / "data"), projects=[{"id": 1, "name": "dlp-core"}], connections=[],
                 agents=[{"id": "lokal", "name": "Qwen", "kind": "goose", "model": "qwen3", "cloud": False, "connection": "local", "workspace_root": str(ws)}])
        self.app = server.App(c, False, {}, d / "config.json", watchdog=False)
        st = self.app.agents.store
        for rid, status in ((7, "fertig"), (8, "fertig"), (11, "läuft")):
            r = st.agent_run_add("lokal", "DLP-1", 1, "", "Export")
            st.agent_run_update(r, status=status)
            if r != rid:                                           # die Nummern im Pfad sollen zu Läufen passen
                with st._conn(True) as cn:
                    cn.execute("update agent_runs set id=? where id=?", (rid, r))
        self.app.flow_action("name", {"id": "DLP-1", "name": "Export Umlaute"})

    def test_scan_lists_only_tinyops_worktrees_with_verdict(self):
        res = self.app.worktrees()
        loc = res["locations"][0]
        self.assertEqual((loc["id"], loc["error"]), ("local", ""))
        by = {Path(w["path"]).name: w for w in loc["items"]}
        self.assertEqual(sorted(by), ["11", "12", "7", "8", "9", "dlp-core-mr3-abcdef12"])
        self.assertEqual({k: w["can"] for k, w in by.items()}, {"7": True, "8": False, "9": False, "11": False, "12": True, "dlp-core-mr3-abcdef12": True})
        self.assertEqual(by["8"]["why"], "1 geänderte Dateien")
        self.assertIn("keinem Branch", by["9"]["why"])
        self.assertEqual(by["11"]["why"], "Lauf 11 läuft")
        self.assertEqual((by["7"]["kind"], by["7"]["run"], by["7"]["name"], by["7"]["branch"]), ("agent", 7, "Export Umlaute", "agent/dlp-1-7"))
        self.assertEqual(by["dlp-core-mr3-abcdef12"]["kind"], "ide")
        self.assertFalse(by["12"]["exists"])
        self.assertEqual((res["total"], res["can"]), (6, 3))

    def test_clean_removes_only_safe_ones_and_keeps_branches(self):
        self.app.worktrees()
        r = self.app.worktrees_clean({"loc": "local", "all": True})
        self.assertEqual((r["removed"], r["kept"]), (3, []))
        left = git(self.repo, "worktree", "list")
        for k in ("7", "dlp-core-mr3-abcdef12", "12"):
            self.assertNotIn("/.tinyops-wt/%s " % k, left + " ")
        for k in ("8", "9", "11"):
            self.assertTrue(Path(self.p[k]).is_dir(), k)
        self.assertIn("agent/dlp-1-7", git(self.repo, "branch", "--list", "agent/*"), "der Branch bleibt")
        self.assertTrue(any(e["action"] == "worktree.clean" for e in self.app.audit_log.export()))

    def test_clean_rechecks_on_the_spot(self):
        self.app.worktrees()
        Path(self.p["7"], "a.txt").write_text("inzwischen geändert\n")     # nach dem Einlesen geändert: bleibt trotzdem
        r = self.app.worktrees_clean({"loc": "local", "paths": [self.p["7"]]})
        self.assertEqual(r["removed"], 0)
        self.assertEqual(r["kept"][0]["why"], "1 geänderte Dateien")
        self.assertTrue(Path(self.p["7"]).is_dir())

    def test_only_paths_from_the_last_scan(self):
        with self.assertRaises(server.UserError):
            self.app.worktrees_clean({"loc": "local", "paths": [self.p["7"]]})        # noch nie eingelesen
        self.app.worktrees()
        with self.assertRaises(server.UserError):
            self.app.worktrees_clean({"loc": "local", "paths": [str(self.d / "eigener-worktree")]})
        with self.assertRaises(server.UserError):
            self.app.worktrees_clean({"loc": "anderswo", "all": True})

    def test_ide_record_goes_too(self):
        st = self.app.store
        st.ide_set("1:feature/x", "gitlab", 1, 3, "abcdef1234", self.p["dlp-core-mr3-abcdef12"], str(self.repo))
        self.app.worktrees()
        self.app.worktrees_clean({"loc": "local", "paths": [self.p["dlp-core-mr3-abcdef12"]]})
        self.assertEqual(st.ide_all(), {})


def _port():
    import socket
    with socket.socket() as so:
        so.bind(("127.0.0.1", 0))
        return so.getsockname()[1]


class AccessSettings(unittest.TestCase):
    def test_network_needs_a_key(self):
        import settings
        os.environ.pop("TINYOPS_ACCESS_TOKEN", None)
        cfg, err = settings.build_config({}, {"access": {"network": True, "allowed_hosts": "Rechner.local, http://x:1"}})
        self.assertIn("access.network", err)
        self.assertIn("access.allowed_hosts", err)
        os.environ["TINYOPS_ACCESS_TOKEN"] = "k" * 32
        self.addCleanup(os.environ.pop, "TINYOPS_ACCESS_TOKEN", None)
        cfg, err = settings.build_config({}, {"access": {"network": True, "allowed_hosts": "rechner.local"}})
        self.assertEqual((err, cfg["bind"], cfg["allowed_hosts"]), ({}, "0.0.0.0", ["rechner.local"]))
        cfg, err = settings.build_config({"bind": "0.0.0.0"}, {"access": {"network": False}})
        self.assertEqual(cfg["bind"], "127.0.0.1")
        v = settings.view({"bind": "0.0.0.0"}, Path("/tmp/c.json"))["access"]
        self.assertEqual((v["network"], v["key"]["set"]), (True, True))


@unittest.skipUnless(__import__("devices").lan_addresses(), "keine Adresse im eigenen Netz")
class AccessServer(unittest.TestCase):
    """Echter Server auf 0.0.0.0 mit Zugangsschlüssel: dieser Rechner frei, von aussen nur mit Schlüssel."""
    KEY = "test-schluessel-" + "x" * 20

    @classmethod
    def setUpClass(cls):
        import time
        import urllib.request
        cls.d = Path(tempfile.mkdtemp())
        cls.port = _port()
        cls.ip = __import__("devices").lan_addresses()[0]
        (cls.d / "config.json").write_text(json.dumps({"data_dir": str(cls.d / "data"), "port": cls.port, "bind": "0.0.0.0"}))
        env = dict(os.environ, TINYOPS_NO_WATCHDOG="1", TINYOPS_HOME=str(cls.d / "home"), TINYOPS_ACCESS_TOKEN=cls.KEY)
        cls.srv = subprocess.Popen([sys.executable, str(ROOT / "server.py"), "--config", str(cls.d / "config.json")], cwd=ROOT, env=env,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(100):
            try:
                urllib.request.urlopen("http://127.0.0.1:%d/healthz" % cls.port, timeout=1)
                break
            except OSError:
                time.sleep(0.2)

    @classmethod
    def tearDownClass(cls):
        cls.srv.terminate()
        cls.srv.wait(5)

    def get(self, host_ip, path, host=None, cookie=None):
        import http.client
        c = http.client.HTTPConnection(host_ip, self.port, timeout=10)
        h = {"Host": host or "%s:%d" % (host_ip, self.port)}
        if cookie:
            h["Cookie"] = cookie
        c.request("GET", path, headers=h)
        r = c.getresponse()
        out = (r.status, r.getheader("Set-Cookie") or "", r.read())
        c.close()
        return out

    def test_this_machine_needs_no_key(self):
        st, _, body = self.get("127.0.0.1", "/api/settings")
        self.assertEqual(st, 200)
        d = json.loads(body)
        self.assertEqual((d["access"]["network"], d["listen"]["bind"], d["listen"]["key"]), (True, "0.0.0.0", True))

    def test_from_the_network_only_with_key(self):
        st, _, _ = self.get(self.ip, "/api/settings")
        self.assertEqual(st, 401, "von der Netz-Adresse ohne Schlüssel")
        st, cookie, _ = self.get(self.ip, "/?token=falsch")
        self.assertEqual(st, 401)
        st, cookie, _ = self.get(self.ip, "/?token=" + self.KEY)
        self.assertEqual(st, 302)
        st, _, _ = self.get(self.ip, "/api/settings", cookie=cookie.split(";")[0])
        self.assertEqual(st, 200)

    def post(self, host_ip, path, cookie=None, body=None):
        import http.client
        c = http.client.HTTPConnection(host_ip, self.port, timeout=10)
        h = {"Host": "%s:%d" % (host_ip, self.port), "X-Requested-With": "tinyops", "Content-Type": "application/json"}
        if cookie:
            h["Cookie"] = cookie
        c.request("POST", path, body=json.dumps(body or {}), headers=h)
        r = c.getresponse()
        out = (r.status, r.read())
        c.close()
        return out

    def test_key_session_has_no_machine_actions(self):
        """2026.49.3 (AUD-01): mit dem Zugangsschlüssel von aussen gelten dieselben Grenzen wie für gekoppelte Geräte."""
        st, cookie, _ = self.get(self.ip, "/?token=" + self.KEY)
        ck = cookie.split(";")[0]
        for path in ("/api/universes/variants", "/api/settings/save", "/api/worktrees/clean", "/api/update/run", "/api/pair/start",
                     "/api/prompts/template", "/api/test/start"):
            st, body = self.post(self.ip, path, cookie=ck)
            self.assertEqual(st, 403, "%s von aussen mit Schlüssel" % path)
        st, _, _ = self.get(self.ip, "/api/universes", cookie=ck)
        self.assertEqual(st, 200, "lesen geht")
        st, body = self.post("127.0.0.1", "/api/universes/variants", body={"variants": []})
        self.assertNotEqual(st, 403, "am Rechner selbst geht es")

    def test_new_routes_answer_over_http(self):
        """2026.49.6: «Speichern» im Wochenbericht ergab 404, weil alles unter /api/settings an der Tabelle vorbeigeht. Jetzt über HTTP geprüft."""
        st, body = self.post("127.0.0.1", "/api/settings/feedback", body={"enabled": True, "repo": ""})
        self.assertEqual(st, 400, body)
        self.assertIn("Repo", json.loads(body)["error"])
        for path, b in (("/api/roadmap/prio", {"order": {}}),):
            st, body = self.post("127.0.0.1", path, body=b)
            self.assertEqual(st, 200, (path, body))
        for path in ("/api/roadmap", "/api/feedback/preview", "/api/universes"):
            st, _, _ = self.get("127.0.0.1", path)
            self.assertEqual(st, 200, path)
        st, body = self.post("127.0.0.1", "/api/roadmap/answer", body={"id": "gibt-es-nicht", "text": "x"})     # 2026.49.7
        self.assertEqual(st, 400, body)
        self.assertIn("Frage", json.loads(body)["error"])

    def test_foreign_host_name_is_refused(self):
        st, _, _ = self.get(self.ip, "/", host="boese.example")
        self.assertEqual(st, 403)


class Pieces(unittest.TestCase):
    def test_child_env_drops_secrets(self):
        """2026.49.3 (AUD-02): Prozesse, die tinyops startet, bekommen keine Zugangsdaten aus seiner Umgebung."""
        import secretstore
        old = dict(os.environ)
        try:
            os.environ.update(TINYOPS_GITLAB_TOKEN="glpat-geheim", TINYOPS_ACCESS_TOKEN="x", MEIN_PFAD="/ok")
            secretstore.SENSITIVE_ENV.add("MEIN_GEHEIMNIS")
            os.environ["MEIN_GEHEIMNIS"] = "y"
            env = secretstore.child_env(REVIEW_PORT=21000)
            self.assertNotIn("TINYOPS_GITLAB_TOKEN", env)
            self.assertNotIn("TINYOPS_ACCESS_TOKEN", env)
            self.assertNotIn("MEIN_GEHEIMNIS", env)
            self.assertEqual((env["MEIN_PFAD"], env["REVIEW_PORT"]), ("/ok", "21000"))
        finally:
            secretstore.SENSITIVE_ENV.discard("MEIN_GEHEIMNIS")
            os.environ.clear()
            os.environ.update(old)
        src = (ROOT / "area_ide.py").read_text(encoding="utf-8") + (ROOT / "area_universe.py").read_text(encoding="utf-8")
        self.assertNotIn("dict(os.environ", src)


    def test_kind(self):
        self.assertEqual(wtclean.kind_of("/x/.tinyops-wt/41"), ("agent", 41))
        self.assertEqual(wtclean.kind_of("/x/.tinyops-wt/41-apply"), ("apply", 41))
        self.assertEqual(wtclean.kind_of("/x/.tinyops-wt/dlp-core-run41"), ("test", 41))
        self.assertEqual(wtclean.kind_of("/x/.tinyops-wt/dlp-core-pr7-0123abcd"), ("ide", None))

    def test_run_removal_reports_a_leftover(self):
        self.assertIn('[ -d "$WD" ] && echo WT-LEFT', agent_scripts.cleanup_script("worktree", "/r", "/r/.tinyops-wt/3", 3))

    def test_ui_and_routes(self):
        js = ui.source(ROOT)
        for s in ("/api/worktrees", "/api/worktrees/clean", "wsWtBtn", "Worktrees aufräumen", "data-wtclean", "/api/settings/access_key",
                  "/api/settings/restart", "Aus dem Netz erreichbar", "acc-hosts"):
            self.assertIn(s, js)
        self.assertIn('"/api/worktrees/clean")', (ROOT / "routes.py").read_text(encoding="utf-8"), "nicht vom gekoppelten Gerät")


if __name__ == "__main__":
    unittest.main()
