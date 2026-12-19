"""2026.51.9, Endspurt A (zweiter Teil): `tinyops-branch` im Lauf. Der Agent sieht Branch, Ausgangsstand, gepusht und Worktrees und
schlägt vor, seinen Agent-Branch zu übernehmen; tinyops zeigt das auf der Branch-Karte (E27). Übernehmen bleibt beim Menschen."""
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
os.environ.setdefault("TINYOPS_HOME", tempfile.mkdtemp())
import agent_scripts  # noqa: E402
import branchmap as bm  # noqa: E402
import server  # noqa: E402

SHA = "0123456789abcdef0123456789abcdef01234567"


def line(**kw):
    return json.dumps(dict({"branch": "agent/T-1-5", "sha": SHA, "ahead": 2, "dirty": 0, "reason": "AK1 erfüllt", "ts": 9}, **kw))


class Rules(unittest.TestCase):
    def test_parse_latest_valid(self):
        text = "\n".join([line(reason="alt"), line(reason="neu"), "kaputt", line(branch="agent/../x"), line(branch='a"b'),
                          line(sha="xyz"), line(reason="  "), line(ahead="viele"), line(ahead=1.5), line(ts=True)])
        p = bm.parse_proposal(text)
        self.assertEqual((p["reason"], p["ahead"], p["sha"], p["dirty"]), ("neu", 2, SHA, 0))
        self.assertIsNone(bm.parse_proposal(""))
        self.assertEqual(bm.parse_proposal(line(reason="a\n  b"))["reason"], "a b")
        self.assertEqual(bm.parse_proposal(line(branch=""))["branch"], "", "detached HEAD ist eine Form, kein Formfehler")

    def test_overflowing_numbers_are_invalid(self):
        """Review vom 19.12.: 1e999 bricht das Einsammeln nicht ab, die Zeile gilt als ungültig."""
        for k in ("ts", "ahead", "dirty"):
            raw = line().replace('"%s": ' % k, '"%s": 1e999, "x": ' % k)
            self.assertIsNone(bm.parse_proposal(raw), k)
            self.assertIsNone(bm.proposal_of({"out_branch": "", "taken": "", "adopt": raw}), k)
        self.assertIsNone(bm.parse_proposal(line(ahead=10 ** 30)))
        self.assertEqual(bm.parse_proposal(line(reason="gut") + "\n" + line().replace('"ts": 9', '"ts": 1e999'))["reason"], "gut")

    def test_problems_decided_here(self):
        """Review vom 19.12.: ob sich ein Vorschlag übernehmen lässt, entscheidet die Fachregel, nicht das Skript."""
        p = bm.parse_proposal
        self.assertEqual(bm.problems(p(line())), [])
        self.assertEqual(bm.problems(p(line(ahead=-1))), [], "Ausgangsstand unbekannt")
        self.assertEqual(bm.problems(p(line(branch="main", ahead=0, dirty=3))),
                         ["kein Agent-Branch (main)", "3 geänderte Dateien, nicht committet", "keine Commits über dem Ausgangsstand"])
        self.assertEqual(bm.problems(p(line(branch=""))), ["kein Agent-Branch (detached HEAD)"])
        self.assertEqual(bm.problems(p(line(branch="agent/"))), ["kein Agent-Branch (agent/)"])
        v = bm.proposal_of({"out_branch": "agent/T-1-5", "taken": "", "adopt": line(dirty=1)})
        self.assertEqual(v["problems"], ["1 geänderte Dateien, nicht committet"])

    def test_proposal_of(self):
        run = {"out_branch": "agent/T-1-5", "taken": "", "adopt": line()}
        self.assertFalse(bm.proposal_of(run)["other"])
        self.assertEqual(bm.proposal_of(run)["problems"], [])
        self.assertTrue(bm.proposal_of(dict(run, out_branch="agent/T-1-6"))["other"])
        self.assertIsNone(bm.proposal_of(dict(run, taken="agent/T-1-5")), "übernommen: kein offener Vorschlag")
        self.assertIsNone(bm.proposal_of(dict(run, adopt="")))
        self.assertIsNone(bm.proposal_of(dict(run, adopt="{kaputt")))
        self.assertIsNone(bm.proposal_of(None))

    def test_on_branch_map(self):
        runs = [{"id": 5, "agent": "a", "project_id": 1, "branch": "feature/T-1", "out_branch": "agent/T-1-5", "mode": "worktree",
                 "status": "fertig", "taken": "", "phase": "develop", "adopt": line()},
                {"id": 6, "agent": "a", "project_id": 1, "branch": "feature/T-1", "out_branch": "agent/T-1-6", "mode": "worktree",
                 "status": "fertig", "taken": "", "phase": "develop"}]
        ab = bm.build("T-1", None, runs, [], [])["repos"][0]["agent_branches"]
        self.assertEqual(ab[0]["proposed"]["reason"], "AK1 erfüllt")
        self.assertIsNone(ab[1]["proposed"])


class Report(unittest.TestCase):
    def test_parse_report_with_branch(self):
        s = agent_scripts.remote_report_script(3)
        self.assertIn('"$R/3.branch"', s)
        self.assertLess(s.index("@@SAY"), s.index("@@BRANCH"))
        self.assertLess(s.index("@@BRANCH"), s.index("@@SESSION"))
        out = ("@@SUMMARY\nBericht\n\n@@CHECKS\nc\n@@AK\na\n@@MANUAL\nm\n@@FINDINGS\nf\n@@SAY\ns\n@@BRANCH\n%s\n@@SESSION\nsession id: x\n"
               "@@TAIL\nlog @@SAY im Log\n@@TAIL\nnoch Log\n" % line())
        p = agent_scripts.parse_report(out)
        self.assertEqual(p["summary"], "Bericht")
        self.assertEqual([p[k].strip() for k in ("checks", "ak", "manual", "findings", "say")], ["c", "a", "m", "f", "s"])
        self.assertEqual(bm.parse_proposal(p["branch"])["sha"], SHA)
        self.assertEqual(p["session"].strip(), "session id: x")
        self.assertEqual(p["tail"], "log @@SAY im Log\n@@TAIL\nnoch Log\n")
        self.assertIsNone(agent_scripts.parse_report("ssh: weg"))
        self.assertIsNone(agent_scripts.parse_report("Text @@CHECKS im Satz"))
        self.assertIn('"$R/{rid}.branch"', (ROOT / "agent_scripts.py").read_text(encoding="utf-8"))      # beim Start weggeräumt

    def test_markers_inside_text_do_not_split(self):
        """Review vom 19.12.: ein Grund mit «@@SESSION und @@TAIL» zerlegt den Bericht nicht."""
        prop = line(reason="Test @@SESSION und @@TAIL erfolgreich")
        out = "@@SUMMARY\nB @@CHECKS\n@@CHECKS\n@@AK\n@@MANUAL\n@@FINDINGS\n@@SAY\n@@BRANCH\n%s\n@@SESSION\nsid\n@@TAIL\nT\n" % prop
        p = agent_scripts.parse_report(out)
        self.assertEqual(p["summary"], "B @@CHECKS")
        self.assertEqual(bm.parse_proposal(p["branch"])["reason"], "Test @@SESSION und @@TAIL erfolgreich")
        self.assertEqual((p["session"].strip(), p["tail"]), ("sid", "T\n"))
        old = agent_scripts.parse_report("@@SUMMARY\nB\n@@CHECKS\nc\n@@AK\n@@MANUAL\n@@FINDINGS\n@@SAY\n@@SESSION\nsid\n@@TAIL\nT")
        self.assertEqual((old["branch"], old["session"].strip(), old["tail"]), ("", "sid", "T"), "ohne @@BRANCH bleibt der Teil leer")

    @unittest.skipUnless(shutil.which("sh"), "sh fehlt")
    def test_real_script_output(self):
        """Das Skript selbst, gegen einen Lauf-Ordner: jeder Teil kommt an, auch wenn eine Datei ohne Zeilenende endet."""
        home = Path(tempfile.mkdtemp())
        r = home / ".tinyops" / "runs"
        r.mkdir(parents=True)
        (r / "3.summary.md").write_text("Bericht ohne Zeilenende")
        (r / "3.checks").write_text('{"cmd": "make", "exit": 0, "secs": 1, "ts": 1}')
        (r / "3.branch").write_text(line(reason="Test @@SESSION und @@TAIL") + "\n")
        (r / "3.log").write_text("Anfang\nsession id: 0123456789abcdef0123456789\nEnde")
        out = subprocess.run(["sh", "-c", agent_scripts.remote_report_script(3)], env=dict(os.environ, HOME=str(home)),
                             capture_output=True, text=True).stdout
        p = agent_scripts.parse_report(out)
        self.assertEqual(p["summary"], "Bericht ohne Zeilenende")
        self.assertEqual(agent_scripts.parse_checks(p["checks"])[0]["cmd"], "make")
        self.assertEqual(bm.parse_proposal(p["branch"])["reason"], "Test @@SESSION und @@TAIL")
        self.assertIn("session id: 0123456789abcdef0123456789", p["session"])
        self.assertTrue(p["tail"].endswith("Ende"))


@unittest.skipUnless(shutil.which("sh") and shutil.which("git"), "sh oder git fehlt")
class Helper(unittest.TestCase):
    """Das Skript gegen ein echtes Repository: nur lesend, ein Vorschlag nur für einen sauberen Agent-Branch mit Commits."""
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        self.runs, self.repo = self.d / "runs", self.d / "repo"
        self.runs.mkdir()
        self.sh = self.d / "tinyops-branch"
        self.sh.write_text(agent_scripts.HELPERS["tinyops-branch"], encoding="utf-8")
        self.env = dict(os.environ, TINYOPS_RUN_DIR=str(self.runs), TINYOPS_RUN_ID="5", GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@x",
                        GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@x", LC_ALL="C.UTF-8")
        self.git("init", "-q", "-b", "main", str(self.repo), cwd=self.d)
        (self.repo / "a.txt").write_text("1\n")
        self.git("add", "-A")
        self.git("commit", "-qm", "start")
        (self.runs / "5.base").write_text(self.git("rev-parse", "HEAD").strip() + "\n")

    def git(self, *a, cwd=None):
        return subprocess.run(["git", *a], cwd=str(cwd or self.repo), env=self.env, capture_output=True, text=True, check=True).stdout

    def run_(self, *a, cwd=None):
        return subprocess.run(["sh", str(self.sh), *a], cwd=str(cwd or self.repo), env=self.env, capture_output=True, text=True)

    def test_show_and_propose(self):
        r = self.run_()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Branch: main bei", r.stdout)
        self.assertIn("0 Commits darüber", r.stdout)
        self.assertIn("Gepusht: nein", r.stdout)
        self.assertIn("Offene Änderungen: 0 Dateien", r.stdout)
        self.assertIn(str(self.repo), r.stdout)
        r = self.run_("übernehmen", "fertig")
        self.assertEqual(r.returncode, 0, r.stderr)
        p = bm.parse_proposal((self.runs / "5.branch").read_text(encoding="utf-8"))
        self.assertEqual(bm.problems(p), ["kein Agent-Branch (main)", "keine Commits über dem Ausgangsstand"], "Fakten, Entscheid in branchmap")
        self.git("switch", "-q", "-c", "agent/T-1-5")
        (self.repo / "a.txt").write_text("2\n")
        self.run_("übernehmen", "fertig")
        p = bm.parse_proposal((self.runs / "5.branch").read_text(encoding="utf-8"))
        self.assertEqual(bm.problems(p), ["1 geänderte Dateien, nicht committet", "keine Commits über dem Ausgangsstand"])
        self.git("commit", "-qam", "AK1")
        self.assertEqual(self.run_("übernehmen").returncode, 2, "Grund fehlt")
        r = self.run_("übernehmen", 'AK1 "erfüllt"\nTests grün')
        self.assertEqual(r.returncode, 0, r.stderr)
        p = bm.parse_proposal((self.runs / "5.branch").read_text(encoding="utf-8"))
        self.assertEqual((p["branch"], p["sha"], p["ahead"], p["dirty"], p["reason"]),
                         ("agent/T-1-5", self.git("rev-parse", "HEAD").strip(), 1, 0, 'AK1 "erfüllt" Tests grün'))
        self.assertEqual(bm.problems(p), [])
        (self.runs / "5.base").unlink()
        self.run_("übernehmen", "ohne Ausgangsstand")
        self.assertEqual(bm.parse_proposal((self.runs / "5.branch").read_text(encoding="utf-8"))["ahead"], -1)

    def test_long_reason_stays_valid_json(self):
        """Review vom 19.12.: gekürzt wird vor dem Escaping; ein Anführungszeichen an der Grenze zerbricht das JSON nicht."""
        self.git("switch", "-q", "-c", "agent/T-1-5")
        for reason in ("x" * 999 + '"', "y" * 998 + "\\z", "ä" * 1200, "x" + "ä" * 1200):
            r = self.run_("übernehmen", reason)
            self.assertEqual(r.returncode, 0, r.stderr)
            p = bm.parse_proposal((self.runs / "5.branch").read_text(encoding="utf-8", errors="replace").splitlines()[-1])
            self.assertIsNotNone(p, reason[-5:])
            self.assertLessEqual(len(p["reason"]), 1000)
        self.assertIn("Agent-Branches hier: agent/T-1-5", self.run_("zeigen").stdout)
        self.assertEqual(self.git("branch", "--list").count("\n"), 2, "legt keinen Branch an")
        self.assertEqual(self.run_("loeschen").returncode, 2)

    def test_outside_git_and_without_run(self):
        self.assertEqual(self.run_(cwd=self.d).returncode, 2)
        env = dict(self.env, TINYOPS_RUN_ID="")
        r = subprocess.run(["sh", str(self.sh)], cwd=str(self.repo), env=env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)


class InApp(unittest.TestCase):
    def setUp(self):
        base = Path(tempfile.mkdtemp())
        c = server.load_config(None)
        c.update(data_dir=str(base / "data"), connections=[],
                 agents=[{"id": "dev", "name": "Dev", "kind": "custom", "connection": "local", "workspace_root": "/tmp", "cloud": False,
                          "command": "true {prompt_file}"}])
        self.app = server.App(c, False, {}, base / "config.json", watchdog=False)

    def test_collect_and_view(self):
        st = self.app.store
        rid = st.agent_run_add("dev", "T-1", 1, "feature/T-1", "Link")
        st.agent_run_update(rid, status="fertig", phase="develop", started=time.time(), finished=time.time(), out_branch="agent/T-1-%d" % rid,
                            mode="worktree")
        rd = self.app.agents.run_dir
        rd.mkdir(parents=True, exist_ok=True)
        (rd / ("%d.branch" % rid)).write_text(line(branch="agent/T-1-%d" % rid, reason="erst") + "\n" + line(branch="agent/T-1-%d" % rid) + "\n")
        self.assertTrue(self.app.agents.collect(st.agent_run(rid)))
        v = self.app.agents.run_view(st.agent_run(rid))
        self.assertEqual((v["adopt"]["reason"], v["adopt"]["other"]), ("AK1 erfüllt", False))
        st.agent_run_update(rid, taken="agent/T-1-%d" % rid)
        self.assertIsNone(self.app.agents.run_view(st.agent_run(rid))["adopt"])


class Wiring(unittest.TestCase):
    def test_prompt_and_page(self):
        self.assertIn("tinyops-branch übernehmen", (ROOT / "prompts" / "agent-tools.md").read_text(encoding="utf-8"))
        js = (ROOT / "static" / "js" / "branchmap.js").read_text(encoding="utf-8")
        self.assertIn("a.proposed", js)
        self.assertIn("Übernehmen vorgeschlagen", js)


if __name__ == "__main__":
    unittest.main()
