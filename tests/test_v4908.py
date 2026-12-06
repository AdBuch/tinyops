"""2026.49.8, Korrektur: Review-Entwürfe wieder an der Zeile und auf Englisch; Environments-Warnungen nicht bei jedem Abgleich."""
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ.setdefault("TINYOPS_HOME", tempfile.mkdtemp())
import gitlab_client  # noqa: E402
import gitlab_review as gr  # noqa: E402
import server  # noqa: E402
import settings  # noqa: E402
import ui  # noqa: E402
from common import HttpStatus, UserError  # noqa: E402
from test_v42 import FakeGitLab  # noqa: E402

DIFF = "@@ -10,4 +10,5 @@ class Foo\n ctx1\n-alt\n+neu1\n+neu2\n ctx2\n@@ -40,3 +41,2 @@ def bar\n x\n-weg\n y\n"


class Lines(unittest.TestCase):
    """Zeilen ausserhalb der Hunks bekommen ihre alte Nummer aus der Verschiebung davor."""
    def test_line_map(self):
        d = {"diff": DIFF, "new_path": "src/Foo.java", "old_path": "src/Foo.java"}
        got = {n: gr.line_map(d, n)[0] for n in (1, 9, 10, 11, 12, 13, 20, 41, 42, 43, 100)}
        self.assertEqual(got, {1: 1, 9: 9, 10: 10, 11: None, 12: None, 13: 12, 20: 19, 41: 40, 42: 42, 43: 43, 100: 100})
        self.assertEqual(gr.line_map(d, 0), (False, "ohne Zeile"))
        for flag in ("deleted_file", "too_large", "collapsed", "new_file"):
            self.assertIs(gr.line_map(dict(d, **{flag: True}), 80)[0], False, flag)
        self.assertIs(gr.line_map(dict(d, diff=""), 80)[0], False, "ohne Diff-Text keine Vermutung")

    def test_match_path(self):
        paths = {"src/main/java/Foo.java": 1, "src/test/java/Foo.java": 1, "web/app.ts": 1}
        cases = {"/home/me/.tinyops-wt/r-12/src/main/java/Foo.java": "src/main/java/Foo.java",
                 "home/me/.tinyops-wt/r-12/web/app.ts": "web/app.ts",
                 "b/web/app.ts": "web/app.ts", "./web/app.ts": "web/app.ts", "web/app.ts": "web/app.ts",
                 "app.ts": "web/app.ts", "Foo.java": None, "main/java/Foo.java": "src/main/java/Foo.java", "README.md": None, "": None}
        for given, want in cases.items():
            self.assertEqual(gr.match_path(given, paths), want, given)

    def test_plan_absolute_path_lands_on_line(self):
        v = {"base_commit_sha": "a", "start_commit_sha": "b", "head_commit_sha": "c",
             "diffs": [{"old_path": "src/Foo.java", "new_path": "src/Foo.java", "diff": DIFF}]}
        f = [{"path": "home/me/.tinyops-wt/r-3/src/Foo.java", "line": 12, "text": "null fehlt", "severity": "hoch"},
             {"path": "src/Foo.java", "line": 20, "text": "Name", "severity": "klein"}]
        p = gr.plan(f, v)
        self.assertEqual((p[0]["position"]["new_path"], p[0]["position"]["new_line"]), ("src/Foo.java", 12))
        self.assertEqual((p[1]["position"]["new_line"], p[1]["position"]["old_line"]), (20, 19))
        self.assertTrue(p[1]["note"].startswith("*Nit:* "))
        self.assertIn("`src/Foo.java:20`", p[1]["general"])


class DraftFallback(unittest.TestCase):
    """Lehnt GitLab eine Position ab, wird der Befund ein allgemeiner Entwurf statt eines Abbruchs."""
    def setUp(self):
        self.gl = FakeGitLab()
        self.addCleanup(self.gl.srv.shutdown)
        c = server.load_config(None)
        c.update(data_dir=tempfile.mkdtemp(), projects=[{"id": 1, "name": "dlp-core"}], gitlab_url=self.gl.url)
        self.app = server.App(c, False, {}, Path("/nonexistent/c.json"), watchdog=False)
        self.app.cfg["gitlab_url"] = self.gl.url
        f = [{"path": "src/Foo.java", "line": 12, "text": "added line", "severity": "hoch"},
             {"path": "src/Foo.java", "line": 9000, "text": "beyond the end", "severity": "mittel"},
             {"path": "README.md", "line": 0, "text": "docs missing", "severity": "mittel"}]
        self.rid = self.app.store.agent_run_add("a1", "1:feature-c", 1, "feature-c", "!9 Kollege C")
        self.app.store.agent_run_update(self.rid, status="fertig", phase="review", started=time.time() - 9, finished=time.time(),
                                        mr=json.dumps({"host": "gitlab", "project_id": 1, "iid": 9, "sha": "c" * 40, "target": "main", "url": "x"}),
                                        findings=json.dumps(f))
        os.environ["TINYOPS_GITLAB_REVIEW_TOKEN"] = "glpat-review-geheim"
        self.addCleanup(os.environ.pop, "TINYOPS_GITLAB_REVIEW_TOKEN", None)
        real = gr.Drafts.create

        def create(drafts, pid, iid, note, position=None):
            if position and position["new_line"] == 9000:
                raise HttpStatus("GitLab: HTTP 400", 400)
            return real(drafts, pid, iid, note, position)
        gr.Drafts.create = create
        self.addCleanup(setattr, gr.Drafts, "create", real)

    def test_rejected_position_becomes_general(self):
        out = self.app.review_drafts({"run": self.rid})
        self.assertEqual((out["created"], out["positioned"], out["general"]), (3, 1, 2))
        self.assertEqual(out["why"], {"von GitLab abgelehnt": 1, "nicht im Diff": 1})
        notes = [d["note"] for d in self.gl.drafts.values()]
        self.assertTrue(any(n.startswith("`src/Foo.java:9000`: beyond the end") for n in notes))
        self.assertFalse(any("reviewed at" in n for n in notes), "lief auf dem aktuellen Stand")
        a = [r for r in self.app.audit_log.export() if r["action"] == "review.drafts"][-1]
        self.assertEqual((a["detail"]["lang"], a["detail"]["why"]["von GitLab abgelehnt"]), ("en", 1))

    def test_other_errors_still_stop(self):
        def boom(drafts, pid, iid, note, position=None):
            raise HttpStatus("GitLab: HTTP 403", 403)
        gr.Drafts.create = boom
        with self.assertRaises(HttpStatus):
            self.app.review_drafts({"run": self.rid})


class Language(unittest.TestCase):
    def test_setting_default_english_and_saved(self):
        self.assertEqual(gr.lang_of({}), "en")
        self.assertEqual(gr.lang_of({"gitlab_review_language": "fr"}), "en")
        cfg, err = settings.build_config(server.load_config(None), {"gitlab": {"url": "https://gitlab.example", "review_language": "de"}})
        self.assertEqual((err, cfg["gitlab_review_language"]), ({}, "de"))
        self.assertEqual(settings.view(cfg, Path("/nonexistent/c.json"))["gitlab"]["review_language"], "de")
        _, err = settings.build_config(server.load_config(None), {"gitlab": {"url": "", "review_language": "xx"}})
        self.assertIn("gitlab.review_language", err)
        cfg, _ = settings.build_config(dict(server.load_config(None), gitlab_review_language="de"), {"gitlab": {"url": ""}})
        self.assertEqual(cfg["gitlab_review_language"], "de", "fehlt das Feld, bleibt der Wert")

    def test_prompt_asks_for_english_findings(self):
        import area_review
        ctx = area_review.ReviewArea._rv_context(None, "Ziel", "", None, False)
        self.assertIn("**auf Englisch**", ctx)
        self.assertIn("## Sprache der Befunde", ctx)
        self.assertIn("auf Deutsch: daraus", area_review.ReviewArea._rv_context(None, "Ziel", "", None, False, lang="de"))

    def test_ui(self):
        js = ui.source(ROOT)
        for s in ('id="gl-rlang"', "review_language: val('gl-rlang')", "r.why"):
            self.assertIn(s, js)


class EnvNoise(unittest.TestCase):
    """Bericht 2026-49: hunderte gleiche Warnungen je Woche. Ein Fehler je Projekt gilt eine Stunde und steht einmal im Log."""
    def setUp(self):
        gitlab_client.ENV_FAILED.clear()
        self.addCleanup(gitlab_client.ENV_FAILED.clear)
        self.calls = []
        test = self

        class H:
            base = "https://gitlab.example/api/v4"
            fail = True

            def get(self, path, params=None, quiet=False):
                test.calls.append((path, quiet))
                if self.fail:
                    raise HttpStatus("GitLab %s: HTTP 403" % path, 403)
                return [{"name": "review/feature-x", "external_url": "https://x.example"}]
        self.H = H

    def client(self):
        c = gitlab_client.GitLabClient.__new__(gitlab_client.GitLabClient)
        c.http = self.H()
        return c

    def test_failure_remembered_one_warning(self):
        c = self.client()
        with self.assertLogs("tinyops.gitlab", level="DEBUG") as lg:
            for _ in range(5):
                self.assertEqual(c._review_app(7, "feature/x"), ("", ""))
                c._env_cache.clear()                           # als wäre die Minute um
            self.assertEqual(self.client()._review_app(7, "feature/x"), ("", ""), "auch nach Neuladen der Einstellungen")
        self.assertEqual(self.calls, [("/projects/7/environments", True)])
        warns = [r for r in lg.records if r.levelname == "WARNING"]
        self.assertEqual(len(warns), 1)
        self.assertIn("nächster Versuch in 60 min", warns[0].getMessage())

    def test_retry_after_an_hour(self):
        c = self.client()
        c._review_app(7, "feature/x")
        key = next(iter(gitlab_client.ENV_FAILED))
        gitlab_client.ENV_FAILED[key] -= gitlab_client.ENV_RETRY + 1
        c._env_cache.clear()
        c.http.fail = False
        with self.assertLogs("tinyops.gitlab", level="INFO") as lg:
            self.assertEqual(c._review_app(7, "feature/x"), ("https://x.example", "review/feature-x"))
        self.assertIn("wieder lesbar", lg.output[0])
        self.assertEqual(gitlab_client.ENV_FAILED, {})
        self.assertEqual(len(self.calls), 2)

    def test_other_projects_still_asked(self):
        c = self.client()
        c._review_app(7, "a")
        c._review_app(8, "a")
        self.assertEqual([p for p, _ in self.calls], ["/projects/7/environments", "/projects/8/environments"])

    def test_quiet_get_logs_debug(self):
        import httpclient
        src = (ROOT / "httpclient.py").read_text(encoding="utf-8")
        self.assertIn("lg.debug if quiet else lg.warning", src)
        self.assertIn("quiet", httpclient.Http.get.__code__.co_varnames)

    def test_server_errors_are_not_remembered(self):
        """Review: 502/503 sind vorübergehend; sonst fehlten die Review-Apps nach der Erholung bis zu einer Stunde."""
        test = self
        for code in (500, 502, 503, 504, 429, 408):
            class Flaky(self.H):
                def get(self, path, params=None, quiet=False, code=code):
                    test.calls.append((path, quiet))
                    raise HttpStatus("GitLab %s: HTTP %s" % (path, code), code)
            c = gitlab_client.GitLabClient.__new__(gitlab_client.GitLabClient)
            c.http = Flaky()
            n = len(self.calls)
            self.assertEqual(c._review_app(9, "x"), ("", ""))
            self.assertEqual(c._review_app(9, "y"), ("", ""), "in derselben Minute keine zweite Anfrage")
            self.assertEqual(gitlab_client.ENV_FAILED, {}, code)
            self.assertEqual(len(self.calls), n + 1, code)

    def test_unreachable_is_not_remembered(self):
        class Down(self.H):
            def get(self, path, params=None, quiet=False):
                raise UserError("GitLab nicht erreichbar")
        c = gitlab_client.GitLabClient.__new__(gitlab_client.GitLabClient)
        c.http = Down()
        self.assertEqual(c._review_app(9, "x"), ("", ""))
        self.assertEqual(gitlab_client.ENV_FAILED, {}, "ohne VPN nicht eine Stunde sperren; das melden die anderen Abfragen")


if __name__ == "__main__":
    unittest.main()
