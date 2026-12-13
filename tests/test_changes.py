"""2026.50.4: Änderungen je Aufgabe, erster Teil: Kriterien mit ihren Commits, Hinweise für die Freigabe, Regel in den Vorlagen."""
import json
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import briefing  # noqa: E402
import changes  # noqa: E402
import server  # noqa: E402

CRIT = [{"n": 1, "text": "Link öffnet"}, {"n": 2, "text": "Link läuft ab"}, {"n": 3, "text": "Hinweis bei altem Link"}]


class Refs(unittest.TestCase):
    def test_forms(self):
        for subject, ak in (("AK2: Ablauf nach 24 h", [2]), ("ak1 - Link öffnen", [1]), ("AK1-3: alles auf einmal", [1, 2, 3]),
                            ("AK6–8: Review-Jobs", [6, 7, 8]), ("AK1, AK3: Text und Hinweis", [1, 3]), ("AK1+AK2 zusammen", [1, 2]),
                            ("[AK4] Tests", [4]), ("Ablauf prüfen Refs: DLP-124 AK2", [2]), ("Refs: AK5", [5])):
            self.assertEqual(changes.refs(subject), {"ak": ak, "kind": "ak"}, subject)

    def test_not_a_criterion(self):
        for subject, kind in (("Vorbereitung: Tabelle anlegen", "prep"), ("Aufräumen: alte Route weg", "cleanup"), ("Review: Zeile prüfen", "review"),
                              ("Merge branch 'main'", "merge"), ("Doku: README", "docs"), ("Fix typo", ""), ("AKTUELL halten", ""),
                              ("Vorbereitungsarbeit", ""), ("Link öffnet jetzt (AK2)", ""), ("", "")):
            self.assertEqual(changes.refs(subject)["kind"], kind, subject)
        self.assertEqual(changes.refs("AK0: nichts")["ak"], [])
        self.assertEqual(changes.refs("AK3-1: verkehrt")["ak"], [])
        # Review 2026.50.4: nur ganze Nummern und Bereiche, kein gültig aussehender Anfang
        for bad in ("AK100: zu gross", "AK1-100: Bereich zu gross", "AK2foo", "AK2-x: halb", "AK1, AK100: Teil ungültig", "Refs: DLP-1 AK123"):
            self.assertEqual(changes.refs(bad), {"ak": [], "kind": ""}, bad)
        self.assertEqual(changes.refs("AK99: Grenze")["ak"], [99])
        self.assertEqual(changes.refs("AK2ü")["ak"], [])

    def test_union_keeps_order_without_duplicates(self):
        a = [{"sha": "aaa1111", "subject": "AK1: a"}, {"sha": "bbb2222", "subject": "AK2: b"}]
        b = [{"sha": "bbb2222", "subject": "AK2: b"}, {"sha": "ccc3333", "subject": "AK3: c"}, {"sha": "", "subject": "leer"}]
        self.assertEqual([c["sha"] for c in changes.union([a, None, b])], ["aaa1111", "bbb2222", "ccc3333"])


class ByCriterion(unittest.TestCase):
    def test_rows_and_hints(self):
        commits = [{"sha": "a1", "subject": "AK1: Link öffnet"}, {"sha": "b2", "subject": "AK1, AK2: Ablauf"}, {"sha": "c3", "subject": "Fix typo"},
                   {"sha": "d4", "subject": "Vorbereitung: Tabelle"}, {"sha": "e5", "subject": "AK9: gibt es nicht"}]
        v = changes.view(CRIT, commits, without_reason=2)
        self.assertEqual({c["n"]: [x["sha"] for x in c["commits"]] for c in v["criteria"]}, {1: ["a1", "b2"], 2: ["b2"], 3: []})
        self.assertEqual([x["sha"] for x in v["loose"]], ["c3"])
        self.assertEqual([x["sha"] for x in v["other"]], ["d4"])
        self.assertEqual([x["sha"] for x in v["unknown"]], ["e5"])
        self.assertEqual(v["missing"], [3])
        self.assertEqual(len(v["hints"]), 4)
        self.assertIn("1 Commit ohne Kriterium (c3)", v["hints"][0])
        self.assertEqual("1 Commit nennt ein Kriterium, das es im Auftrag nicht gibt (e5).", v["hints"][1])
        self.assertEqual(v["hints"][2], "Kriterium AK3 ohne Commit.")
        self.assertIn("2 Dateien ohne Begründung", v["hints"][3])

    def test_no_commits_no_commit_hints(self):
        v = changes.view(CRIT, [])
        self.assertEqual((v["missing"], v["hints"], v["commits"]), ([], [], 0))
        self.assertEqual(changes.view([], [{"sha": "a1", "subject": "AK1: x"}])["hints"], ["1 Commit nennt ein Kriterium, das es im Auftrag nicht gibt (a1)."])

    def test_extra_criteria_from_agent_do_not_count(self):
        """Review 2026.50.4: meldet der Agent AK9, das nicht im Auftrag stand, bleibt AK9 unbekannt (briefing.merge markiert es extra)."""
        crit = briefing.merge(CRIT, [{"n": 9, "state": "ok", "note": "selbst ausgedacht"}])
        self.assertTrue(crit[-1]["extra"])
        v = changes.view(crit, [{"sha": "a1", "subject": "AK9: eigenes Kriterium"}, {"sha": "b2", "subject": "AK1-3: alles"}])
        self.assertEqual([c["n"] for c in v["criteria"]], [1, 2, 3])
        self.assertEqual([x["sha"] for x in v["unknown"]], ["a1"])
        self.assertTrue(any("im Auftrag nicht gibt (a1)" in h for h in v["hints"]))

    def test_all_assigned_is_quiet(self):
        commits = [{"sha": "a1", "subject": "AK1: a"}, {"sha": "b2", "subject": "AK2-3: b"}, {"sha": "c3", "subject": "Aufräumen: c"}]
        self.assertEqual(changes.view(CRIT, commits)["hints"], [])


class InTheApp(unittest.TestCase):
    """Lauf-Ansicht (Reiter «Kriterien», Freigabe-Kasten) und Prüfliste je Ticket (Weiche) zeigen die Commits je Kriterium."""
    def setUp(self):
        c = server.load_config(None)
        c.update(data_dir=tempfile.mkdtemp(), projects=[{"id": 1, "name": "core"}],
                 agents=[{"id": "a1", "name": "Dev", "kind": "claude", "connection": "local"}])
        self.app = server.App(c, False, {}, Path("/nonexistent/c.json"), watchdog=False)
        st = self.app.store
        res = lambda commits: json.dumps({"commits": commits, "files": [{"st": "M", "path": "link.py"}], "stat": "1 file changed", "dirty": 0, "secrets": []})
        self.dev1 = st.agent_run_add("a1", "T-7", 1, "feature/T-7", "Link")
        st.agent_run_update(self.dev1, status="fertig", started=time.time() - 90, finished=time.time() - 60, criteria=json.dumps(CRIT), phase="develop",
                            summary="## Kurz\nLink\n\n## Was und warum\n- `link.py` – Funktion: Ablauf – weil", result=res([{"sha": "a1b2c3d", "subject": "AK1: Link öffnet"}]))
        self.dev2 = st.agent_run_add("a1", "T-7", 1, "feature/T-7", "Link")
        st.agent_run_update(self.dev2, status="fertig", started=time.time() - 30, finished=time.time(), criteria=json.dumps(CRIT), phase="develop",
                            summary="## Kurz\nLink", resume_of=str(self.dev1),
                            result=res([{"sha": "a1b2c3d", "subject": "AK1: Link öffnet"}, {"sha": "e4f5a6b", "subject": "AK2: Ablauf"}, {"sha": "0c0ffee", "subject": "wip"}]))

    def test_run_view(self):
        v = self.app.agents.run_view(self.app.store.agent_run(self.dev2))
        ch = v["changes"]
        self.assertEqual({c["n"]: [x["sha"] for x in c["commits"]] for c in ch["criteria"]}, {1: ["a1b2c3d"], 2: ["e4f5a6b"], 3: []})
        self.assertTrue(any("ohne Kriterium (0c0ffee)" in h for h in ch["hints"]))
        self.assertTrue(any("AK3 ohne Commit" in h for h in ch["hints"]))
        self.assertTrue(any("1 Datei ohne Begründung" in h for h in ch["hints"]))        # dev2 hat keinen Abschnitt «Was und warum»
        self.assertIsNone(self.app.agents.run_view(dict(self.app.store.agent_run(self.dev2), phase="review"))["changes"])

    def test_ticket_list_unions_all_develop_runs(self):
        out = self.app.test_list("T-7")
        rows = {i["n"]: [c["sha"] for c in i["commits"]] for i in out["items"] if i["source"] == "Kriterium"}
        self.assertEqual(rows, {1: ["a1b2c3d"], 2: ["e4f5a6b"], 3: []})
        self.assertEqual([c["sha"] for c in out["changes"]["loose"]], ["0c0ffee"])
        self.assertEqual(out["changes"]["missing"], [3])
        self.assertEqual(out["changes"]["commits"], 3)

    def test_extra_reported_criterion_in_app(self):
        """Review 2026.50.4: AK9 vom Agenten gemeldet, aber nicht im Auftrag: weder in der Lauf-Ansicht noch in der Prüfliste ein Kriterium für Commits."""
        st = self.app.store
        st.agent_run_update(self.dev2, ak=json.dumps([{"n": 9, "state": "ok", "note": "extra"}]),
                            result=json.dumps({"commits": [{"sha": "9999999", "subject": "AK9: extra"}], "files": [], "stat": "", "dirty": 0, "secrets": []}))
        v = self.app.agents.run_view(st.agent_run(self.dev2))
        self.assertEqual([c["n"] for c in v["changes"]["criteria"]], [1, 2, 3])
        self.assertEqual([x["sha"] for x in v["changes"]["unknown"]], ["9999999"])
        out = self.app.test_list("T-7")
        self.assertEqual([x["sha"] for x in out["changes"]["unknown"]], ["9999999"])
        extra = [i for i in out["items"] if i["source"] == "Kriterium" and i["text"] == "(nicht im Auftrag)"]
        self.assertTrue(all("commits" not in i for i in extra))

    def test_without_agent_runs(self):
        self.assertIsNone(self.app.test_list("T-8")["changes"])


class Wired(unittest.TestCase):
    def test_templates_and_ui(self):
        for f in ("agent-task.md", "agent-followup.md"):
            t = (ROOT / "prompts" / f).read_text(encoding="utf-8")
            self.assertIn("Ein Commit je Kriterium oder Teilschritt", t, f)
            self.assertIn("`Vorbereitung:` oder `Aufräumen:`", t, f)
        self.assertIn("`AK2: …`", (ROOT / "prompts" / "agent-resume.md").read_text(encoding="utf-8"))
        ag = (ROOT / "static" / "js" / "agents.js").read_text(encoding="utf-8")
        we = (ROOT / "static" / "js" / "weiche.js").read_text(encoding="utf-8")
        self.assertIn("r.changes.hints", ag)
        self.assertIn("Commits ohne Kriterium", ag)
        self.assertIn("chg.hints", we)
        self.assertIn('class="wcm"', we)


if __name__ == "__main__":
    unittest.main()
