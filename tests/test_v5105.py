"""2026.51.5, Korrektur: Review-Befunde an der richtigen Zeile, mit Bereich und Seite des Diffs; passt die Zeile nicht, sagt tinyops das."""
import hashlib
import json
import os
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
import agent_rules  # noqa: E402
import agent_scripts  # noqa: E402
import gitlab_review as gr  # noqa: E402
import review_findings as rf  # noqa: E402
import server  # noqa: E402
import ui  # noqa: E402
from common import HttpStatus  # noqa: E402
from test_v42 import FakeGitLab  # noqa: E402

# Zeilen (alt, neu): ctx1 (10,10) · -alt (11) · +neu1 (11) · +neu2 (12) · ctx2 (12,13) | x (40,41) · -weg (41) · y (42,42)
DIFF = "@@ -10,4 +10,5 @@ class Foo\n ctx1\n-alt\n+neu1\n+neu2\n ctx2\n@@ -40,3 +41,2 @@ def bar\n x\n-weg\n y\n"
V = {"base_commit_sha": "a", "start_commit_sha": "b", "head_commit_sha": "c",
     "diffs": [{"old_path": "src/Foo.java", "new_path": "src/Foo.java", "diff": DIFF},
               {"old_path": "src/Neu.java", "new_path": "src/Neu.java", "new_file": True, "diff": "@@ -0,0 +1,3 @@\n+a\n+b\n+c\n"},
               {"old_path": "src/Weg.java", "new_path": "src/Weg.java", "deleted_file": True, "diff": "@@ -1,3 +0,0 @@\n-a\n-b\n-c\n"}]}


def code(path, old, new):
    return "%s_%d_%d" % (hashlib.sha1(path.encode()).hexdigest(), old, new)


def F(path, line, text="Befund hier", **kw):
    return dict({"path": path, "line": line, "text": text, "severity": "mittel"}, **kw)


class Parse(unittest.TestCase):
    """Bereich und alte Fassung aus jedem Weg, auf dem Befunde ankommen."""
    def test_spec(self):
        self.assertEqual([rf.spec(x) for x in ("42", "42-48", "alt:17", "alt 17-19", "old:3", "x", "", 7)],
                         [(42, 0, "new"), (42, 48, "new"), (17, 0, "old"), (17, 19, "old"), (3, 0, "old"), (0, 0, "new"), (0, 0, "new"), (7, 0, "new")])

    def test_loc_and_where(self):
        self.assertEqual(rf.loc({"path": "a"}, 48, 42), {"path": "a", "line": 42, "end": 48}, "rückwärts genannt")
        self.assertEqual(rf.loc({"path": "a"}, 5, 5, "old"), {"path": "a", "line": 5, "side": "old"})
        self.assertEqual(rf.loc({"path": "a"}, 0, 9, "old"), {"path": "a", "line": 0}, "ohne Zeile kein Bereich, keine Seite")
        self.assertEqual([rf.where(rf.loc({"path": "a"}, *x)) for x in ((0,), (4,), (4, 9), (4, 0, "old"), (4, 6, "old"))],
                         ["a", "a:4", "a:4-9", "a:alt:4", "a:alt:4-6"])

    def test_report_ways(self):
        t = "```findings\nsrc/A.java:42-48 | hoch | Bereich hier\nsrc/A.java:alt:17 | mittel | entfernte Zeile\nsrc/A.java:5 | klein | wie bisher\n```"
        f = rf.from_report(t)
        self.assertEqual([(x["line"], x.get("end"), x.get("side")) for x in f], [(42, 48, None), (17, None, "old"), (5, None, None)])
        b = rf.from_report("- `web/x.ts`, Zeilen 14–20: fehlt der Hinweis\n- `web/y.ts:alt:3` war besser so")
        self.assertEqual([(x["path"], x["line"], x.get("end"), x.get("side")) for x in b], [("web/x.ts", 14, 20, None), ("web/y.ts", 3, None, "old")])
        j = rf.from_report('```json\n[{"file": "a.py", "old_line": 3, "message": "Entfernt, aber gebraucht"},'
                           ' {"file": "b.py", "line": 4, "end_line": 9, "message": "Bereich im JSON"}]\n```')
        self.assertEqual([(x["line"], x.get("end"), x.get("side")) for x in j], [(3, None, "old"), (4, 9, None)])
        tab = rf.from_report("| Datei | Zeile | Befund |\n|---|---|---|\n| a.py | alt 5-7 | Tabelle alt |\n| b.py | 8 | einfach |\n")
        self.assertEqual([(x["line"], x.get("end"), x.get("side")) for x in tab], [(5, 7, "old"), (8, None, None)])

    def test_clean_list_keeps_range_and_side(self):
        out = rf.clean_list([{"path": "a.py", "line": 4, "end": 9, "side": "old", "text": "von dir", "severity": "hoch"},
                             {"path": "b.py", "line": "7", "end": "3", "text": "rückwärts"}, {"path": "c.py", "line": 2, "side": "links", "text": "Seite?"}])
        self.assertEqual([rf.where(x) for x in out], ["a.py:alt:4-9", "b.py:3-7", "c.py:2"])

    def test_helper_writes_range_and_side(self):
        d = Path(tempfile.mkdtemp())
        sh = d / "tinyops-finding"
        sh.write_text(agent_scripts.HELPERS["tinyops-finding"])
        env = dict(os.environ, TINYOPS_RUN_DIR=str(d), TINYOPS_RUN_ID="5")
        codes = {}
        for z in ("12", "42-48", "alt:17", "alt:17-19", "48-42", "7-7", "-", "4x", "1-x", "alt:", "neu:3"):
            codes[z] = subprocess.run(["sh", str(sh), "src/A.java", z, "Text " + z], env=env, capture_output=True).returncode
        self.assertEqual({z for z, c in codes.items() if c}, {"4x", "1-x", "alt:"})
        got = agent_rules.parse_findings((d / "5.findings").read_text())
        self.assertEqual([rf.where(x) for x in got], ["src/A.java:12", "src/A.java:42-48", "src/A.java:alt:17", "src/A.java:alt:17-19",
                                                      "src/A.java:42-48", "src/A.java:7", "src/A.java", "src/A.java:3"])
        old = agent_rules.parse_findings('{"path": "x.py", "line": 3, "text": "alte Zeile ohne Felder", "severity": "hoch"}\n')
        self.assertEqual(old, [{"path": "x.py", "line": 3, "text": "alte Zeile ohne Felder", "severity": "hoch"}], "Läufe von vorher bleiben gleich")


class Plan(unittest.TestCase):
    """Wo ein Befund in GitLab landet: Zeile, Bereich (line_range), alte Fassung, oder allgemein mit Grund."""
    def test_old_map(self):
        d = V["diffs"][0]
        got = {n: gr.old_map(d, n)[0] for n in (5, 10, 11, 12, 20, 40, 41, 42, 50)}
        self.assertEqual(got, {5: 5, 10: 10, 11: None, 12: 13, 20: 21, 40: 41, 41: None, 42: 42, 50: 50})
        for n in got:                                    # unveränderte und Kontext-Zeilen passen zu line_map in Gegenrichtung
            if got[n] is not None:
                self.assertEqual(gr.line_map(d, got[n])[0], n, n)
        self.assertEqual(gr.old_map(V["diffs"][1], 1), (False, "neue Datei hat keine alte Fassung"))
        self.assertEqual(gr.old_map(V["diffs"][2], 2), (None, ""), "entfernte Zeile einer gelöschten Datei")

    def test_positions(self):
        p = gr.plan([F("src/Foo.java", 11, end=13), F("src/Foo.java", 11, side="old"), F("src/Foo.java", 40, side="old"),
                     F("src/Weg.java", 2, side="old"), F("src/Foo.java", 12)], V)
        self.assertEqual([x["how"] for x in p], ["bereich", "alt", "alt", "alt", "zeile"])
        r = p[0]["position"]
        self.assertEqual((r["new_line"], r["old_line"]), (13, 12), "verankert am Ende des Bereichs wie in GitLab")
        self.assertEqual(r["line_range"], {"start": {"line_code": code("src/Foo.java", 12, 11), "type": "new", "new_line": 11},
                                           "end": {"line_code": code("src/Foo.java", 12, 13), "old_line": 12, "new_line": 13}},
                         "unveränderte Zeile ohne Typ (Review vom 18.12.), sonst zeigt GitLab das Ende mit der alten Nummer")
        self.assertEqual(p[0]["single"]["new_line"], 11, "Rückfall: erste Zeile")
        self.assertTrue(p[0]["single_note"].startswith("*(lines 11–13)* "))
        self.assertNotIn("lines", p[0]["note"], "GitLab zeigt den Bereich selbst")
        self.assertEqual(p[1]["position"].get("old_line"), 11)
        self.assertNotIn("new_line", p[1]["position"], "entfernte Zeile: nur old_line")
        self.assertEqual((p[2]["position"]["old_line"], p[2]["position"]["new_line"]), (40, 41))
        self.assertEqual((p[3]["position"]["old_line"], p[3]["position"].get("new_line")), (2, None))
        self.assertNotIn("old_line", p[4]["position"])

    def test_old_range(self):
        p = gr.plan([F("src/Foo.java", 40, end=41, side="old")], V)[0]
        self.assertEqual(p["how"], "bereich")
        self.assertEqual(p["position"]["line_range"]["end"], {"line_code": code("src/Foo.java", 41, 42), "type": "old", "old_line": 41})
        self.assertEqual(p["position"]["line_range"]["start"], {"line_code": code("src/Foo.java", 40, 41), "old_line": 40, "new_line": 41})
        self.assertEqual(p["position"]["old_line"], 41)
        self.assertNotIn("new_line", p["position"])

    def test_not_fitting_says_why(self):
        p = gr.plan([F("src/Neu.java", 9), F("src/Neu.java", 2, end=9), F("src/Neu.java", 2, side="old"), F("src/Foo.java", 11, side="old", end=0),
                     F("src/Weg.java", 2), F("NEU.md", 3)], V, lang="de")
        self.assertEqual([(x["how"], x.get("why") or x.get("why_end") or "") for x in p],
                         [("allgemein", "Zeile nach dem Dateiende"), ("zeile", "Ende des Bereichs: Zeile nach dem Dateiende"),
                          ("allgemein", "neue Datei hat keine alte Fassung"), ("alt", ""), ("allgemein", "Datei gelöscht"), ("allgemein", "nicht im Diff")])
        self.assertTrue(p[1]["note"].startswith("*(Zeilen 2–9)* "), "Bereich im Text, wenn GitLab ihn nicht zeigen kann")
        self.assertNotIn("line_range", p[1]["position"])
        self.assertIn("`src/Neu.java:2` (alte Fassung): ", p[2]["note"])
        self.assertIn("`NEU.md:3`: ", p[5]["note"])


class Drafts(unittest.TestCase):
    """Lehnt GitLab den Bereich ab, landet der Befund an der ersten Zeile; die Liste in tinyops sagt, wo jeder Befund gelandet ist."""
    def setUp(self):
        self.gl = FakeGitLab()
        self.addCleanup(self.gl.srv.shutdown)
        c = server.load_config(None)
        c.update(data_dir=tempfile.mkdtemp(), projects=[{"id": 1, "name": "demo"}], gitlab_url=self.gl.url)
        self.app = server.App(c, False, {}, Path("/nonexistent/c.json"), watchdog=False)
        self.app.cfg["gitlab_url"] = self.gl.url
        f = [F("src/Foo.java", 11, "range ok", end=12, severity="hoch"), F("src/Foo.java", 11, "range rejected", end=13),
             F("src/Foo.java", 11, "removed line", side="old"), F("README.md", 4, "not in diff", severity="klein")]
        self.rid = self.app.store.agent_run_add("a1", "1:feature-c", 1, "feature-c", "!9 Kollege C")
        self.app.store.agent_run_update(self.rid, status="fertig", phase="review", started=time.time() - 9, finished=time.time(),
                                        mr=json.dumps({"host": "gitlab", "project_id": 1, "iid": 9, "sha": "c" * 40, "target": "main", "url": "x"}),
                                        findings=json.dumps(f))
        os.environ["TINYOPS_GITLAB_REVIEW_TOKEN"] = "glpat-review-geheim"
        self.addCleanup(os.environ.pop, "TINYOPS_GITLAB_REVIEW_TOKEN", None)
        real = gr.Drafts.create

        def create(drafts, pid, iid, note, position=None):
            if position and position.get("line_range") and "rejected" in note:
                raise HttpStatus("GitLab: HTTP 400", 400)
            return real(drafts, pid, iid, note, position)
        gr.Drafts.create = create
        self.addCleanup(setattr, gr.Drafts, "create", real)

    def view(self):
        return self.app._rv_findings(self.app.agents.run_view(self.app.agents.store.agent_run(self.rid)))

    def test_range_fallback_and_placed(self):
        out = self.app.review_drafts({"run": self.rid})
        self.assertEqual((out["created"], out["positioned"], out["general"]), (4, 3, 1))
        notes = {d["note"].split("\n")[0]: d for d in self.gl.drafts.values() if "note" in d and "position" in d}
        self.assertIn("line_range", notes["**Important:** range ok"]["position"])
        single = notes["*(lines 11–13)* range rejected"]["position"]
        self.assertEqual((single.get("new_line"), "line_range" in single), (11, False))
        self.assertEqual(notes["removed line"]["position"].get("old_line"), 11)
        self.assertEqual({(x["at"], x["how"], x["why"]) for x in out["placed"]},
                         {("src/Foo.java:11-12", "bereich", ""), ("src/Foo.java:11-13", "zeile", "Bereich von GitLab abgelehnt"),
                          ("src/Foo.java:alt:11", "alt", ""), ("README.md:4", "allgemein", "nicht im Diff")})
        shown = {rf.where(x): x.get("placed") for x in self.view()}
        self.assertEqual(shown["README.md:4"], {"how": "allgemein", "why": "nicht im Diff"})
        self.assertEqual(shown["src/Foo.java:11-12"]["how"], "bereich")

    def test_copy_is_readable_again(self):
        t = self.app.review_copy({"run": self.rid})["text"]
        self.assertIn("`src/Foo.java:11-12`", t)
        self.assertIn("`src/Foo.java:alt:11`", t)
        self.assertEqual(sorted(rf.where(x) for x in rf.from_report(t)), sorted(rf.where(x) for x in self.view()))

    def test_edit_keeps_range_and_side(self):
        self.app.review_findings({"run": self.rid, "findings": [{"path": "src/Foo.java", "line": 11, "end": 12, "side": "new", "text": "von dir", "severity": "hoch"},
                                                                {"path": "src/Foo.java", "line": 11, "end": 0, "side": "old", "text": "alt von dir"}]})
        self.assertEqual(sorted(rf.where(x) for x in self.view()), ["src/Foo.java:11-12", "src/Foo.java:alt:11"])


class Texts(unittest.TestCase):
    def test_prompts_and_ui(self):
        for name, own in (("agent-mr-review.md", "git diff"), ("agent-mr-review-api.md", "MR.diff")):
            p = (ROOT / "prompts" / name).read_text(encoding="utf-8")
            for s in ("`42-48`", "`alt:17`", own, "nicht ab dem Anfang eines Hunks"):
                self.assertIn(s, p, (name, s))
            block = p.split("```findings", 1)[1].split("```", 1)[0]
            self.assertEqual(len(rf.from_report("```findings" + block + "```")), 1)
        js = ui.source(ROOT)
        for s in ("function rvAt(", "function rvPlaced(", 'data-rvef="end"', 'data-rvef="side"', "esc(rvAt(f))"):
            self.assertIn(s, js)


if __name__ == "__main__":
    unittest.main()
