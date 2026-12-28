"""2026.53.1: Diff ansehen, Review-Art nach dem Autor, Bewertung der Vorprüfung."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("TINYOPS_HOME", tempfile.mkdtemp())
import flow  # noqa: E402
import github  # noqa: E402
import mrdiff  # noqa: E402
import mrgroup  # noqa: E402
import review_level as rl  # noqa: E402
import routes  # noqa: E402
import server  # noqa: E402
from common import UserError  # noqa: E402

DIFF = "@@ -3,4 +3,5 @@ class A\n a\n-b\n--- x\n+B\n+++ y\n+C\n d\n\\ No newline at end of file\n"
F = {"path": "a/B.java", "line": 4, "text": "NPE bei leerer Liste", "severity": "hoch"}


class Diff(unittest.TestCase):
    def test_numbers_and_lines_that_look_like_headers(self):
        (h,), add, rem, cut = mrdiff.hunks(DIFF, 99)
        self.assertEqual(h["lines"], [[" ", 3, 3, "a"], ["-", 4, 0, "b"], ["-", 5, 0, "-- x"], ["+", 0, 4, "B"], ["+", 0, 5, "++ y"], ["+", 0, 6, "C"],
                                      [" ", 6, 7, "d"], ["\\", 0, 0, "No newline at end of file"]])
        self.assertEqual((h["head"], add, rem, cut), ("class A", 3, 2, False))

    def test_nothing_missing_silently(self):
        d = mrdiff.parse([{"new_path": "a", "old_path": "a", "diff": DIFF}, {"new_path": "b", "old_path": "a0", "diff": "", "renamed_file": True},
                          {"new_path": "c.png", "old_path": "c.png", "diff": "", "new_file": True}, {"new_path": "g", "old_path": "g", "diff": "", "too_large": True}])
        self.assertEqual([f["status"] for f in d["files"]], ["geändert", "umbenannt", "neu", "geändert"])
        self.assertEqual((d["files"][0]["note"], d["files"][1]["old"], d["add"], d["del"]), ("", "a0", 3, 2))
        self.assertTrue(d["files"][2]["note"] and "Zu gross" in d["files"][3]["note"])
        big = "@@ -0,0 +1,9999 @@\n" + "+x\n" * (mrdiff.MAX_LINES + 5)
        f = mrdiff.parse([{"new_path": "a", "diff": big}])["files"][0]
        self.assertEqual((len(f["hunks"][0]["lines"]), f["add"]), (mrdiff.MAX_LINES, mrdiff.MAX_LINES + 5))
        self.assertIn("Gekürzt", f["note"])
        self.assertEqual(mrdiff.parse([{"new_path": "a"}] * (mrdiff.MAX_FILES + 2))["more"], 2)

    def test_stable(self):
        heads = ["1", "2", "2", "2"]
        self.assertEqual(mrdiff.stable(lambda: heads.pop(0), lambda: "x"), ("2", "x"))
        n = iter(range(9))
        with self.assertRaises(mrdiff.Moving):
            mrdiff.stable(lambda: str(next(n)), lambda: "x")

    def test_github(self):
        c = mrdiff.from_github([{"filename": "n", "previous_filename": "o", "status": "renamed", "patch": DIFF}, {"filename": "g", "status": "modified", "changes": 9}])
        f = mrdiff.parse(c)["files"]
        self.assertEqual((f[0]["old"], f[0]["status"]), ("o", "umbenannt"))
        self.assertIn("Zu gross", f[1]["note"])

        class Broken(github.Client):
            def __init__(self): pass
            def get(self, *a, **k): return None
        with self.assertRaises(github.GitHubError):
            Broken().pr_files("a/b", 1)


class Groups(unittest.TestCase):
    def test_kinds(self):
        for path, want in (("src/main/java/a/Foo.java", "code"), ("src/test/java/a/FooTest.java", "test"), ("src/app/x.component.ts", "ui"), ("src/app/x.component.spec.ts", "test"),
                           ("src/main/resources/db/migration/V1__a.sql", "db"), ("helm/values.yaml", "config"), ("Dockerfile", "config"), ("package-lock.json", "deps"), ("pom.xml", "deps"),
                           ("README.md", "docs"), ("a/logo.svg", "asset"), ("pkg/x_test.go", "test"), ("src/Audit.java", "code"), ("src/latest.py", "code"), ("src/Contest.java", "code"), ("tests/test_a.py", "test")):
            self.assertEqual(mrgroup.group(path), want, path)

    def cases(self, path, diff):
        return [(c["suite"], c["name"], c["state"], c["expect"]) for c in mrgroup.tests(mrdiff.parse([{"new_path": path, "diff": diff}])["files"][0])]

    def test_typescript(self):
        self.assertEqual(self.cases("a.spec.ts", "@@ -1,6 +1,8 @@\n describe('Filter', () => {\n   it('findet alles', () => {\n-    expect(a).toBe(1);\n+    expect(a).toBe(2);\n   });\n"
                                    "+  it('ist leer', () => {\n+    expect(b).toEqual([]);\n+  });\n-  it('alt', () => {\n"),
                         [("Filter", "findet alles", "geändert", ["expect(a).toBe(2);"]), ("Filter", "ist leer", "neu", ["expect(b).toEqual([]);"]), ("Filter", "alt", "entfernt", [])])

    def test_java(self):
        self.assertEqual(self.cases("src/test/java/ATest.java", "@@ -0,0 +1,9 @@\n+  @Test\n+  void returnsEmptyListForNull() {\n+    assertThat(x).isEmpty();\n+  }\n+  @Test\n+  @DisplayName(\"Kunde ohne Adresse\")\n+  void a1() {\n+    helper(x);\n+  }\n"),
                         [("", "returns empty list for null", "neu", ["assertThat(x).isEmpty();"]), ("", "Kunde ohne Adresse", "neu", [])])

    def test_python_and_go_and_head(self):
        self.assertEqual(self.cases("tests/test_a.py", "@@ -9,2 +9,2 @@ def test_leere_liste(self):\n-    self.assertEqual(a, 1)\n+    self.assertEqual(a, 2)\n     x = 1\n"),
                         [("", "leere liste", "geändert", ["self.assertEqual(a, 2)"])])
        self.assertEqual(self.cases("a_test.go", "@@ -1 +1 @@\n-func TestHTTPRetry(t *testing.T) {\n+func TestHTTPRetry(t *testing.TB) {\n"), [("", "HTTP retry", "geändert", [])])

    def test_report_section(self):
        self.assertEqual(mrgroup.from_report("bereit\n\n## Tests in Worten\nLeere Liste bleibt leer.\n\n## Rest\nx"), "Leere Liste bleibt leer.")
        self.assertEqual(mrgroup.from_report("nichts"), "")


class Level(unittest.TestCase):
    def test_by_author_and_host(self):
        lv = rl.put({}, "gitlab", "Anna", "apprentice")
        self.assertEqual(rl.of(lv, {"host": "gitlab", "author": "anna"}), "apprentice")
        self.assertEqual(rl.of(lv, {"host": "github", "author": "anna"}), "")
        self.assertEqual(rl.put(lv, "gitlab", "anna", ""), {})
        for a, x in (("anna", "chef"), ("", "senior"), ("a b", "senior")):
            with self.assertRaises(ValueError):
                rl.put({}, "gitlab", a, x)
        self.assertEqual(rl.load("kaputt"), {})
        p = flow.review_panel({"review": [{"kind": "review", "author": "anna", "iid": 1, "project_id": 1, "ref": "r1"}]}, lv)
        self.assertEqual(p["level"], {"r1": "apprentice"})

    def test_prompt(self):
        self.assertEqual(rl.context(""), [])
        for x in rl.LEVELS:
            self.assertIn("Massstab ist für alle gleich", "\n".join(rl.context(x)))

    def test_only_at_the_machine(self):
        self.assertTrue(routes.machine_only("POST", "/api/review/level"))
        self.assertFalse(routes.machine_only("POST", "/api/review/rate"))


class Rating(unittest.TestCase):
    def test_stricter_wins_and_misses_do_not_count(self):
        g = rl.grade("**bereit zum Mergen**", [F])
        self.assertEqual((g["grade"], g["said"], g["count"]["hoch"]), ("not_yet", "bereit zum Mergen", 1))
        self.assertEqual(rl.grade("bereit zum Mergen", [dict(F, rated=-1)])["grade"], "ready")
        self.assertEqual(rl.grade("bereit zum Mergen", [dict(F, severity="mittel")])["grade"], "minor")
        self.assertEqual(rl.grade("noch nicht bereit zum Mergen", [])["grade"], "not_yet")
        self.assertEqual(rl.grade("", [])["grade"], "open")

    def test_rate_and_quality(self):
        rows = rl.rate(rl.rate([], F, 1), F, -1)
        self.assertEqual((len(rows), rl.rated(rows, F), rl.rated(rows, dict(F, line=5))), (1, -1, 0))
        self.assertEqual(rl.rate(rows, F, 0), [])
        with self.assertRaises(ValueError):
            rl.rate([], F, 5)
        runs = [{"agent": "q", "mr": json.dumps({"rated": rows + [{"v": 1}]})}, {"agent": "x", "mr": json.dumps({"rated": [{"v": 1}]})}, {"agent": "q", "mr": "kaputt"}, {"agent": "q", "mr": ""}]
        self.assertEqual(rl.quality(runs, "q"), {"up": 1, "down": 1})


class InApp(unittest.TestCase):
    def setUp(self):
        d = Path(tempfile.mkdtemp())
        c = server.load_config(None)
        c.update(data_dir=str(d / "data"), projects=[{"id": 1, "name": "core"}], connections=[],
                 agents=[{"id": "q", "name": "Qwen", "kind": "goose", "model": "m", "cloud": False, "connection": "local", "workspace_root": str(d / "ws")}])
        self.app = app = server.App(c, False, {}, d / "config.json", watchdog=False)
        self.it = {"host": "gitlab", "project_id": 1, "iid": 9, "branch": "b", "title": "T", "sha": "c0ffee", "author": "anna", "keys": [], "url": "u", "project": "core"}
        app._find_mr = lambda host, pid, iid: dict(self.it, host=host) if iid == 9 else None

        class C:
            def mr(s, p, i): return {"sha": "c0ffee1234567890"}
            def mr_detail(s, p, i): return {}
            def mr_changes(s, p, i): return [{"new_path": "a/B.java", "old_path": "a/B.java", "diff": DIFF}]
            def file_at(s, p, path, ref): return b"x\n"
            def clone_urls(s, p): return {"ssh": "git@gitlab.example:g/core.git"}
        app.client = C()
        app._ws_repo_for = lambda host, pid: ""

    def test_diff_without_clone(self):
        d = self.app.review_diff({"project_id": 1, "iid": 9})
        self.assertEqual((d["sha"], d["repo"], d["add"]), ("c0ffee123456", False, 3))
        self.assertEqual(d["clone"], "git clone --filter=blob:none git@gitlab.example:g/core.git")
        with self.assertRaises(UserError):
            self.app.review_diff({"project_id": 1, "iid": 8})

        class G:
            def pr_head(s, full, n): return "abc"
            def pr_files(s, full, n): return [{"filename": "x", "status": "added", "patch": "@@ -0,0 +1 @@\n+1"}]
        self.app.github = G()
        self.assertEqual(self.app.review_diff({"host": "github", "project_id": 1, "iid": 9})["files"][0]["status"], "neu")

    def test_level_reaches_the_agent_without_the_name(self):
        got = []
        self.app.agents.start = lambda rid, prompt, *a, **k: got.append(prompt)
        self.app.review_level({"host": "gitlab", "author": "anna", "level": "apprentice"})
        self.assertEqual(self.app.review_options({"project_id": 1, "iid": 9})["level"], "apprentice")
        self.app.review_start({"project_id": 1, "iid": 9, "agent": "q"})
        self.assertIn("in Ausbildung", got[0])
        self.assertNotIn("anna", got[0])

    def test_rate_is_kept_and_shown(self):
        st = self.app.agents.store
        rid = self.app.agents.assign("q", self.app._rv_key(1, self.it), 1, "b", "T")
        st.agent_run_update(rid, status="fertig", phase="review", summary="bereit zum Mergen", findings=json.dumps([F]), mr=json.dumps({"project_id": 1, "iid": 9, "sha": "c0ffee"}))
        run = self.app.review_state({"project_id": 1, "iid": 9})["runs"][0]
        self.assertEqual(run["grade"]["grade"], "not_yet")
        self.app.review_rate({"run": rid, "at": "a/B.java:4", "text": F["text"], "value": -1})
        run = self.app.review_state({"project_id": 1, "iid": 9})["runs"][0]
        self.assertEqual((run["findings"][0]["rated"], run["grade"]["grade"], run["quality"]), (-1, "ready", {"up": 0, "down": 1}))
        with self.assertRaises(UserError):
            self.app.review_rate({"run": rid, "at": "a/B.java:4", "text": "anderer", "value": 1})


if __name__ == "__main__":
    unittest.main()
