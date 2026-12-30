"""2026.53.8: Testen auf dem Agenten-Rechner: Kontext und Namespace je Rechner, Befehle je Projekt, dieselbe Testumgebung für Agent und dich."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
os.environ.setdefault("TINYOPS_HOME", tempfile.mkdtemp())
import agent_scripts  # noqa: E402
import agents  # noqa: E402
import reviewenv  # noqa: E402
import routes  # noqa: E402
import server  # noqa: E402
import settings  # noqa: E402
import testspot  # noqa: E402
from common import UserError  # noqa: E402
from test_agents import HAVE_TMUX, Env, cfg, git_repo, service, wait_for  # noqa: E402

KUBE = {"context": "dev/agent", "namespace": "dlp-agent"}


class Rules(unittest.TestCase):
    def test_kube_needs_a_namespace(self):
        self.assertEqual(testspot.clean_kube({"context": " a@b ", "namespace": "ns-1"}), ({"context": "a@b", "namespace": "ns-1"}, ""))
        self.assertEqual(testspot.clean_kube({}), (None, ""))
        self.assertEqual(testspot.clean_kube({"namespace": "x"})[0], {"context": "", "namespace": "x"})
        for bad in ({"context": "a"}, {"namespace": "A_b"}, {"namespace": "-x"}, {"context": "a b", "namespace": "x"}, {"context": "--all", "namespace": "x"}, {"namespace": "x;rm"}):
            self.assertTrue(testspot.clean_kube(bad)[1], bad)

    def test_commands_always_carry_context_and_namespace(self):
        t = testspot.script(dict(testspot.KINDS["helm"], image="reg.ch/app"), KUBE, "DLP-1 'x", 7)
        self.assertIn("helm --kube-context dev/agent --namespace dlp-agent upgrade --install ti-dlp-1-x-7", t)
        self.assertIn("kubectl --context dev/agent --namespace dlp-agent logs", t)
        self.assertIn('${TE_CTX:+--kube-context "$TE_CTX"}', testspot.script(testspot.KINDS["helm"], {"context": "", "namespace": "n"}, "T", 7))
        with self.assertRaises(UserError):
            testspot.script(testspot.KINDS["helm"], {}, "T", 7)
        testspot.script(testspot.KINDS["compose"], {}, "T", 7)          # ohne Kubernetes geht Compose
        self.assertLessEqual(len(testspot.name_of("X" * 200, 123456)), 53)

    def test_clean_project(self):
        self.assertEqual(testspot.clean({"kind": ""}), (None, ""))
        ok = dict(testspot.KINDS["compose"], kind="compose")
        self.assertEqual(testspot.clean(ok)[0]["up"], ok["up"])
        for bad in (dict(ok, down=""), dict(ok, up="a\nb"), dict(ok, url="ftp://x"), dict(ok, kind="x")):
            self.assertTrue(testspot.clean(bad)[1])
        helm = dict(testspot.KINDS["helm"], kind="helm", image="reg.ch:5000/team/app")
        self.assertEqual(testspot.clean(helm)[1], "")
        self.assertEqual(testspot.clean(dict(helm, image="app", push=""))[1], "", "nur lokal bauen braucht keine Registry")
        for bad in (dict(helm, image=""), dict(helm, image="reg.ch/app:latest"), dict(helm, image="team/app"), dict(helm, image="reg.ch/App"), dict(helm, image="reg.ch/a;rm"),
                    dict(helm, push="docker push reg.ch/app:1.0"), dict(helm, build="docker build ."), dict(helm, image="", build="", push="")):
            self.assertTrue(testspot.clean(bad)[1], bad)

    def test_why_not(self):
        e = dict(testspot.KINDS["compose"])
        self.assertIn("nur die Änderungen", testspot.why_not({"mode": "api"}, e))
        self.assertTrue(testspot.why_not({"mode": "shared"}, e))
        self.assertIn("Einstellungen", testspot.why_not({"mode": "worktree"}, None))
        self.assertEqual(testspot.why_not({"mode": "worktree"}, e), "")

    def test_own_review_env_uses_the_fixed_namespace(self):
        k = reviewenv.KINDS["k8s"]
        self.assertNotIn("create namespace", k["up"])
        self.assertNotIn("delete namespace", k["down"])
        self.assertEqual(reviewenv.fill("{helm} x {name}", {"helm": "helm --namespace n", "name": "a b"}), "helm --namespace n x 'a b'")

    def test_review_env_stops_where_it_was_started(self):
        prev = {"state": "läuft", "down": "helm x alt", "target": "alt"}
        self.assertEqual((reviewenv.down_of(prev, "neu"), reviewenv.down_of(dict(prev, state="gestoppt"), "neu"), reviewenv.down_of({}, "neu")), ("helm x alt", "neu", "neu"))
        self.assertTrue(reviewenv.target_changed(prev, "neu"))
        self.assertFalse(reviewenv.target_changed(prev, "alt") or reviewenv.target_changed({"state": "läuft"}, "neu") or reviewenv.target_changed(dict(prev, state="gestoppt"), "neu"))

    def test_only_at_the_machine(self):
        self.assertTrue(routes.machine_only("POST", "/api/testenv"))
        self.assertTrue(routes.machine_only("POST", "/api/settings/test/kube"))
        self.assertFalse(routes.machine_only("GET", "/api/testenv"))


class Check(unittest.TestCase):
    OUT = "tool:kubectl\ntool:helm\ncurrent:dev\nctx:dev\nctx:arn:aws:eks:x/y\ncan:create deployments.apps:yes\ncan:delete deployments.apps:yes\ncan:create services:yes\ncan:get pods:yes\ncan:get pods --subresource=log:yes\nother:%s\nall:no\n"

    def view(self, out, kube=None):
        return testspot.check(kube or {"context": "dev", "namespace": "a"}, lambda sc: (0, out, ""))

    def test_states(self):
        r = self.view(self.OUT % "no")
        self.assertEqual({s["state"] for s in r["steps"]}, {"ok"})
        self.assertEqual(r["contexts"], ["dev", "arn:aws:eks:x/y"])
        self.assertEqual(self.view(self.OUT % "yes")["steps"][-1]["state"], "warn", "darf mehr als seinen Namespace")
        self.assertEqual(self.view(self.OUT.replace("create services:yes", "create services:no") % "no")["steps"][-2]["state"], "warn")
        self.assertEqual(self.view(self.OUT.replace("get pods:yes", "get pods:?") % "?")["steps"][-1]["state"], "bad", "keine Antwort ist nie grün")
        self.assertEqual(self.view(self.OUT % "no", {"context": "weg", "namespace": "a"})["steps"][-1]["state"], "bad")
        self.assertEqual(self.view("")["steps"][0]["state"], "bad")

    def test_script_runs(self):
        d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, d, True)
        (d / "kubectl").write_text('#!/bin/sh\necho "$@" >> %s/calls\ncase "$*" in *get-contexts*) echo dev;; *current*) echo dev;; *all-namespaces*) echo no;; *"namespace default"*) echo no;; *can-i*) echo yes;; esac\n' % d)
        (d / "kubectl").chmod(0o755)
        env = dict(os.environ, PATH="%s:%s" % (d, os.environ["PATH"]), SHELL="/bin/false")

        def sh(sc):
            r = subprocess.run(["sh", "-c", sc], capture_output=True, text=True, env=env)
            return r.returncode, r.stdout, r.stderr
        r = testspot.check({"context": "dev", "namespace": "ns"}, sh)
        self.assertEqual([s["state"] for s in r["steps"] if s["name"].startswith(("Rechte", "Grenze", "Kontext"))], ["ok"] * 3, r)
        self.assertIn("--context dev --namespace ns --request-timeout=8s auth can-i get pods --subresource=log", (d / "calls").read_text())


class OnTheAgent(unittest.TestCase):
    """Echtes Skript, echter Worktree: der Agent und du steuern dieselbe Testumgebung."""
    def setUp(self):
        self.d = d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, d, True)
        git_repo(d / "ws" / "core", {"code.txt": "alt\n"})
        up = 'echo "hoch {name} $TE_PORT" && cat code.txt && echo {sha} > %s/up && test ! -f kaputt' % d
        env = {"kind": "custom", "up": up, "down": "rm -f %s/up" % d, "logs": "echo log von {name}", "url": "http://localhost:{port}/{name}"}
        c = server.load_config(None)
        c.update(data_dir=str(d / "data"), projects=[{"id": 7, "name": "core", "data_class": "restricted", "agent_dir": "core", "agent_env": env}], connections=[],
                 agents=[{"id": "dev", "name": "Dev", "kind": "custom", "connection": "local", "workspace_root": str(d / "ws"), "cloud": False, "command": "sh %s/agent.sh" % d}])
        (d / "agent.sh").write_text("tinyops-env test start > %s/said 2>&1; echo $? >> %s/said; echo neu > code.txt; git add -A; git -c user.name=T -c user.email=t@x commit -qm x\n" % (d, d))
        self.app = server.App(c, False, {}, d / "config.json", watchdog=False)
        self.svc = self.app.agents
        self.svc.run_dir = d / "runs"                       # je Test eigene Läufe (die Nummern wiederholen sich)
        self.rid = self.svc.assign("dev", "T-1", 7, "main", "Titel")
        self.svc.start(self.rid, "los", 7, "main")
        self.wait(lambda: self.svc.poll(force=True) or self.svc.store.agent_run(self.rid)["status"] == "fertig")
        self.wt = Path(self.svc.store.agent_run(self.rid)["wt"])

    def wait(self, fn):
        end = time.time() + 25
        while time.time() < end:
            if fn():
                return
            time.sleep(0.2)
        self.fail("Zeit um")

    def state(self, *want):
        self.wait(lambda: self.app.testenv(self.rid)["state"] in want)
        return self.app.testenv(self.rid)

    def test_agent_and_you_share_it(self):
        said = (self.d / "said").read_text()
        name = "ti-t-1-%d" % self.rid
        self.assertIn("hoch " + name, said)
        self.assertIn("alt", said)
        self.assertTrue(said.strip().endswith("0"))
        st = self.app.testenv(self.rid)
        self.assertEqual((st["state"], st["name"], st["url"]), ("läuft", name, "http://localhost:%d/%s" % (testspot.port_of(self.rid), name)), "was der Agent startet, siehst du")
        old = st["sha"]
        self.assertEqual((self.d / "up").read_text().strip(), old)
        self.app.testenv(self.rid, "up")                       # du rollst den Endstand aus
        self.wait(lambda: self.app.testenv(self.rid)["sha"] != old and self.app.testenv(self.rid)["state"] == "läuft")
        self.assertIn("neu", self.app.testenv(self.rid)["log"])
        self.assertIn("log von " + name, self.app.testenv(self.rid, "logs")["text"])
        with self.assertRaises(agents.AgentError) as cm:
            self.svc.remove(self.rid)
        self.assertIn("steht noch", str(cm.exception))
        self.app.testenv(self.rid, "down")
        self.state("gestoppt")
        self.assertFalse((self.d / "up").exists())
        self.svc.remove(self.rid)

    def test_failure_is_shown_and_can_be_cleaned(self):
        (self.wt / "kaputt").write_text("")
        self.app.testenv(self.rid, "up")
        st = self.state("fehler")
        self.assertEqual((st["rc"], st["dirty"]), ("1", 1))
        self.app.testenv(self.rid, "down")
        self.state("gestoppt")

    def test_one_command_at_a_time_and_broken_ones_show(self):
        p = self.svc.run_dir / ("te%d.lock" % self.rid)
        p.mkdir()
        (p / "pid").write_text(str(os.getpid()))
        f = self.svc.run_dir / ("%d.testenv" % self.rid)
        r = subprocess.run(["sh", str(f), "up"], capture_output=True, text=True, env=dict(os.environ, TINYOPS_RUN_DIR=str(self.svc.run_dir), TE_WD=str(self.wt)))
        self.assertEqual(r.returncode, 3)
        s = self.svc.run_dir / ("te%d.state" % self.rid)
        s.write_text("startet\n\n\n\n\n")
        self.assertEqual(self.app.testenv(self.rid)["state"], "startet")
        (p / "pid").write_text("999999")
        self.assertEqual(self.app.testenv(self.rid)["state"], "unklar", "abgebrochen heisst nie «läuft»")

    def test_changed_settings_still_stop_what_runs(self):
        """Namespace geändert, Eintrag gelöscht: gestoppt wird, was wirklich läuft (Review vom 29.12.)."""
        p, d = self.app.cfg["projects"][0], self.d
        p["agent_env"] = {"kind": "custom", "up": "echo {namespace} > %s/ns-{namespace}" % d, "down": "rm %s/ns-{namespace}" % d, "logs": "", "url": ""}
        self.app.testenv(self.rid, "down")
        self.wait(lambda: not self.app.testenv(self.rid)["ok"])
        self.assertIn("Namespace", self.app.testenv(self.rid)["why"])
        self.app.cfg["kube"] = {"context": "", "namespace": "alt"}
        self.app.testenv(self.rid, "up")
        self.assertEqual(self.state("läuft")["kube"]["namespace"], "alt")
        self.app.cfg["kube"] = {"context": "", "namespace": "neu"}
        self.assertEqual(self.app.testenv(self.rid)["kube"]["namespace"], "alt", "angezeigt wird, wo es wirklich steht")
        with self.assertRaises(UserError) as cm:
            self.app.testenv(self.rid, "up")
        self.assertIn("Zuerst stoppen", str(cm.exception))
        self.app.cfg.pop("kube")
        self.assertEqual(self.app.testenv(self.rid)["state"], "läuft")
        p.pop("agent_env")
        self.assertEqual(self.app.testenv(self.rid)["state"], "läuft")
        with self.assertRaises(agents.AgentError):
            self.svc.remove(self.rid)
        self.app.testenv(self.rid, "down")
        self.wait(lambda: not (d / "ns-alt").exists())
        self.wait(lambda: not self.app.testenv(self.rid)["ok"])
        self.svc.remove(self.rid)

    def test_branch_and_sha_stay_the_same_until_stopped(self):
        d = self.d
        self.app.testenv(self.rid, "down")
        self.state("gestoppt")
        self.app.cfg["projects"][0]["agent_env"] = {"kind": "custom", "up": "mkdir -p %s/r/{branch}-{sha}" % d, "down": "rmdir %s/r/{branch}-{sha}" % d, "logs": "echo {branch}-{sha}", "url": ""}
        self.app.testenv(self.rid, "up")
        sha = self.state("läuft")["sha"]
        subprocess.run(["git", "-C", str(self.wt), "checkout", "-q", "-b", "anders"], check=True)
        subprocess.run(["git", "-C", str(self.wt), "-c", "user.name=T", "-c", "user.email=t@x", "commit", "-q", "--allow-empty", "-m", "x"], check=True)
        self.assertRegex(self.app.testenv(self.rid, "logs")["text"], "^agent/.*-%s$" % sha)
        self.app.testenv(self.rid, "down")
        self.state("gestoppt")
        self.assertEqual([x for x in (d / "r").rglob("*%s" % sha)], [])

    def test_empty_context_is_fixed_when_started(self):
        """Kein Kontext eingestellt, und jemand wechselt ihn zwischen Starten und Stoppen (Review vom 29.12.)."""
        d = Path(tempfile.mkdtemp(dir=self.d))
        (d / "kubectl").write_text('#!/bin/sh\ncase "$1" in config) cat %s/now;; *) echo "$@" >> %s/calls;; esac\n' % (d, d))
        (d / "kubectl").chmod(0o755)
        (d / "now").write_text("eins\n")
        entry = {"up": "{kubectl} apply x", "down": "{kubectl} delete x", "logs": "", "url": ""}
        (d / "1.testenv").write_text(testspot.script(entry, {"context": "", "namespace": "ns"}, "T", 1))
        run = lambda a: subprocess.run(["sh", str(d / "1.testenv"), a], capture_output=True, text=True,
                                       env=dict(os.environ, TINYOPS_RUN_DIR=str(d), TE_WD=str(d), SHELL="/bin/false", PATH="%s:%s" % (d, os.environ["PATH"])))
        self.assertEqual(run("up").returncode, 0)
        self.assertEqual(testspot.parse(run("raw").stdout)["target"], "ns eins")
        (d / "now").write_text("zwei\n")
        self.assertEqual(run("up").returncode, 6)
        self.assertEqual(run("down").returncode, 0)
        self.assertEqual((d / "calls").read_text().splitlines(), ["--context eins --namespace ns apply x", "--context eins --namespace ns delete x"])

    def test_own_review_env_keeps_its_target(self):
        d, app = self.d, self.app
        pe = {"kind": "custom", "up": "touch %s/rv-{namespace}" % d, "down": "rm %s/rv-{namespace}" % d, "url": ""}
        vals = {"name": "n", "port": "1", "path": str(d), "sha": "", "branch": "", "ticket": "T"}
        go = lambda a: app._renv_start("k", "T", pe, str(d), dict(vals), a)
        done = lambda s: self.wait(lambda: app._renv_state("k").get("state") == s and "k" not in app._renv_live)
        app.cfg["kube"] = {"context": "c", "namespace": "alt"}
        go("up"), done("läuft")
        app.cfg["kube"] = {"context": "c", "namespace": "neu"}
        with self.assertRaises(UserError):
            go("up")
        go("down"), done("gestoppt")
        self.assertFalse((d / "rv-alt").exists())
        go("up"), done("läuft")
        self.assertTrue((d / "rv-neu").exists())

    def test_build_and_push_before_start(self):
        """Reihenfolge, Tag je Stand, Abbruch beim ersten Fehler, lokale Images weg nach dem Stoppen."""
        d = Path(tempfile.mkdtemp(dir=self.d))
        wt = git_repo(d / "wt")
        for n in ("docker", "helm"):
            (d / n).write_text('#!/bin/sh\necho "%s $@" >> %s/calls\n[ "$1" = push ] && [ -f %s/zu ] && { echo denied; exit 9; }\ntrue\n' % (n, d, d))
            (d / n).chmod(0o755)
        entry = dict(testspot.KINDS["helm"], image="reg.ch/app")
        (d / "1.testenv").write_text(testspot.script(entry, KUBE, "T", 1))
        env = dict(os.environ, TINYOPS_RUN_DIR=str(d), TE_WD=str(wt), SHELL="/bin/false", PATH="%s:%s" % (d, os.environ["PATH"]))
        run = lambda a: subprocess.run(["sh", str(d / "1.testenv"), a], capture_output=True, text=True, env=env)
        calls = lambda: (d / "calls").read_text().splitlines()
        (d / "zu").write_text("")
        r = run("up")
        self.assertEqual(r.returncode, 9)
        self.assertIn("docker login", r.stdout)
        self.assertEqual([c.split()[1] for c in calls()], ["build", "push"], "ohne Push kein Start")
        (d / "zu").unlink()
        self.assertEqual(run("up").returncode, 0)
        sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=wt, capture_output=True, text=True).stdout[:12]
        tag = "ti-t-1-" + sha
        self.assertEqual(testspot.parse(run("raw").stdout)["tag"], tag)
        self.assertEqual(calls()[-3:-1], ["docker build -t reg.ch/app:%s ." % tag, "docker push reg.ch/app:%s" % tag])
        self.assertIn("--set image.repository=reg.ch/app --set image.tag=%s" % tag, calls()[-1])
        (wt / "neu").write_text("x")
        run("up")
        dirty = testspot.parse(run("raw").stdout)["tag"]
        self.assertRegex(dirty, "^%s-[0-9]+$" % tag, "nicht Committetes bekommt einen eigenen Tag")
        self.assertEqual(run("down").returncode, 0)
        self.assertEqual(sorted(c for c in calls() if " image rm " in c), sorted("docker image rm reg.ch/app:" + t for t in (tag, dirty)))
        self.assertFalse((d / "te1.images").exists())

    def test_failed_rebuild_keeps_the_running_one(self):
        """Bau des neuen Commits scheitert: Anzeige, Logs und Stoppen gelten weiter dem laufenden Stand (Review vom 29.12.)."""
        d = Path(tempfile.mkdtemp(dir=self.d))
        wt = git_repo(d / "wt")
        git = lambda *a: subprocess.run(["git", "-c", "user.name=T", "-c", "user.email=t@x", *a], cwd=wt, check=True, capture_output=True, text=True).stdout.strip()

        def write(down):
            (d / "1.testenv").write_text(testspot.script({"image": "app", "build": "test ! -f %s/kaputt && echo {image}" % d, "up": "touch %s/r-{sha}" % d, "down": down, "logs": "echo {sha}", "url": ""}, {}, "T", 1))
        run = lambda a: subprocess.run(["sh", str(d / "1.testenv"), a], capture_output=True, text=True, env=dict(os.environ, TINYOPS_RUN_DIR=str(d), TE_WD=str(wt), SHELL="/bin/false"))
        (d / "kaputt").write_text("")
        write("rm %s/r-*" % d)
        self.assertNotEqual(run("up").returncode, 0)
        self.assertEqual(run("down").returncode, 0, "nie ausgerollt: der Stopp-Befehl würde nur scheitern")
        (d / "kaputt").unlink()
        self.assertEqual(run("up").returncode, 0)
        old = git("rev-parse", "HEAD")
        git("commit", "-q", "--allow-empty", "-m", "neu")
        (d / "kaputt").write_text("")
        r = run("up")
        self.assertIn("Der bisherige Stand läuft weiter", r.stdout)
        st = testspot.parse(run("raw").stdout)
        self.assertEqual((st["state"], st["sha"], run("logs").stdout.strip()), ("fehler", old, old))
        self.assertEqual(run("down").returncode, 0)
        self.assertEqual(list(d.glob("r-*")), [])
        # Stopp-Befehl hängt am Commit: ein neuer Stand darf den laufenden nicht verwaisen lassen
        (d / "kaputt").unlink()
        write("rm %s/r-{sha}" % d)
        self.assertEqual(run("up").returncode, 0)
        git("commit", "-q", "--allow-empty", "-m", "noch einer")
        self.assertEqual(run("up").returncode, 6)
        self.assertEqual((run("down").returncode, list(d.glob("r-*"))), (0, []))
        # Derselbe Commit, aber anderer Image-Name in den Einstellungen
        mark = lambda image: (d / "1.testenv").write_text(testspot.script({"image": image, "up": "touch %s/r-{image}" % d, "down": "rm %s/r-{image}" % d, "logs": "", "url": ""}, {}, "T", 1))
        mark("alt")
        self.assertEqual(run("up").returncode, 0)
        self.assertEqual(run("up").returncode, 0, "derselbe Stand darf neu ausgerollt werden")
        mark("neu")
        self.assertEqual(run("up").returncode, 6)
        self.assertEqual((run("down").returncode, list(d.glob("r-*"))), (0, []))

    def test_parallel_starts_never_mix(self):
        """Agent und Oberfläche starten gleichzeitig mit verschiedenen Einstellungen: gestoppt wird, was wirklich lief (Review vom 29.12.)."""
        for n in range(6):
            d = Path(tempfile.mkdtemp(dir=self.d))
            env = dict(os.environ, TINYOPS_RUN_DIR=str(d), TE_WD=str(d), SHELL="/bin/false")
            if n % 2:                                  # dazu eine verwaiste Sperre
                (d / "te1.lock").mkdir()
                (d / "te1.lock" / "pid").write_text("999999")
            for w in "abc":
                (d / ("%s.testenv" % w)).write_text(testspot.script({"up": "touch %s/r-%s" % (d, w), "down": "rm %s/r-%s" % (d, w), "logs": "", "url": ""}, {}, "T", 1))
            ps = [subprocess.Popen(["sh", str(d / ("%s.testenv" % w)), "up"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) for w in "abc"]
            rcs = [x.wait(30) for x in ps]
            self.assertEqual(rcs.count(0), 1, rcs)
            self.assertEqual(len(list(d.glob("r-*"))), 1)
            self.assertEqual(subprocess.run(["sh", str(d / "a.testenv"), "down"], env=env, capture_output=True).returncode, 0)
            self.assertEqual(list(d.glob("r-*")), [])

    def test_timeout_ends_the_whole_tree(self):
        for path in (os.environ["PATH"], None):                    # mit setsid und ohne (dann über ps)
            d = Path(tempfile.mkdtemp(dir=self.d))
            env = dict(os.environ, TINYOPS_RUN_DIR=str(d), TE_WD=str(d), SHELL="/bin/false")
            sc = testspot.script({"up": "sh -c '(sleep 6; touch %s/spaet) & wait'; true" % d, "down": "true", "logs": "", "url": ""}, {}, "T", 1, limit=2)
            if path is None:
                sc = sc.replace("command -v setsid", "command -v gibtesnicht")
            (d / "1.testenv").write_text(sc)
            r = subprocess.run(["sh", str(d / "1.testenv"), "up"], env=env, capture_output=True, text=True, timeout=30)
            self.assertNotEqual(r.returncode, 0)
            self.assertEqual((d / "te1.state").read_text().splitlines()[0], "fehler")
            self.assertFalse((d / "te1.lock").exists())
            time.sleep(5)
            self.assertFalse((d / "spaet").exists(), "nach dem Abbruch legt niemand mehr etwas an")

    def test_retention_keeps_what_is_needed_to_stop(self):
        d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, d, True)
        for n in ("te1.state", "te1.sh", "12.log"):
            (d / n).write_text("")
            os.utime(d / n, (1, 1))
        subprocess.run("find %s -maxdepth 1 -type f -mtime +3 ! -name '%s' -delete" % (d, testspot.KEEP), shell=True, check=True)
        self.assertEqual(sorted(x.name for x in d.iterdir()), ["te1.sh", "te1.state"])
        self.assertIn("testspot.KEEP", (ROOT / "agents.py").read_text(encoding="utf-8"))

    def test_key_survives_deleted_predecessors(self):
        st = self.svc.store
        ids = [self.rid]
        for _ in range(2):
            n = st.agent_run_add("dev", "T-1", 7, "main", "t")
            st.agent_run_update(n, status="fertig", mode="worktree", wt=str(self.wt), resume_of=str(ids[-1]))
            st.agent_run_update(ids[-1], wt="", next_run=str(n))
            self.app.lauf_dateien({"id": n, "ticket": "T-1", "agent": "dev"})
            ids.append(n)
        name = self.app.testenv(ids[-1])["name"]
        self.assertEqual(name, "ti-t-1-%d" % self.rid)
        self.svc.remove(ids[1]), self.svc.remove(ids[0])
        self.assertEqual((self.app.testenv(ids[-1])["name"], self.app.testenv(ids[-1])["state"]), (name, "läuft"))

    def test_no_credentials_for_test_commands(self):
        self.app.cfg["projects"][0]["agent_env"]["up"] = "env > %s/env" % self.d
        with mock.patch.dict(os.environ, {"TINYOPS_GITLAB_TOKEN": "glpat-geheim"}):
            self.app.testenv(self.rid, "up")
            self.wait(lambda: (self.d / "env").exists() and self.app.testenv(self.rid)["state"] == "läuft")
        self.assertNotIn("geheim", (self.d / "env").read_text())

    def test_plan_offers_both_targets(self):
        """Bauplan: Standard-Ziel und das andere als eigene Datei; tinyops-env wählt, die App lehnt ein fremdes Ziel ab."""
        import test_buildplan
        p = self.app.cfg["projects"][0]
        p["agent_env"] = testspot.clean({"kind": "plan", "plan": test_buildplan.PLAN})[0]
        run = self.app._spot().run_of(self.rid)
        self.assertEqual([(k, "# Ziel: compose" in v) for k, v in self.app._spot().files(run).items()], [("testenv", True)], "ohne Namespace bleibt Compose")
        st = self.app.testenv(self.rid)
        self.assertEqual((st["ok"], [t["id"] for t in st["targets"]]), (True, ["compose"]))
        self.app.cfg["kube"] = KUBE
        files = self.app._spot().files(run)
        self.assertEqual(sorted(files), ["testcompose", "testenv"])
        self.assertTrue(all(agent_scripts.RUN_FILE_RE.fullmatch(k) and len(v) < 40000 for k, v in files.items()))
        self.assertEqual([t["id"] for t in self.app.testenv(self.rid)["targets"]], ["cluster", "compose"])
        p["agent_env"]["plan"].pop("compose")
        with self.assertRaises(UserError):
            self.app.testenv(self.rid, "up", "compose")
        got = self.app.testplan((ROOT / "prompts" / "build-analysis.md").read_text(encoding="utf-8"))
        self.assertTrue(got["projects"][0]["summary"])
        self.assertIn("- core", self.app.testplan()["prompt"])
        self.assertTrue(routes.machine_only("POST", "/api/testenv/plan"))

    def test_helper_picks_the_target(self):
        r = self.d / "runs"
        (r / "5.testenv").write_text("#!/bin/sh\n# Ziel: cluster\necho standard $1\n")
        (r / "5.testcompose").write_text("#!/bin/sh\n# Ziel: compose\necho anderes $1\n")
        (r / "envtool").write_text(agent_scripts.HELPERS["tinyops-env"])
        go = lambda *a: subprocess.run(["sh", str(r / "envtool"), "test", *a], capture_output=True, text=True, env=dict(os.environ, TINYOPS_RUN="5", TINYOPS_RUN_ID="5", TINYOPS_RUN_DIR=str(r)))
        self.assertEqual([go("start", *z).stdout.strip() for z in ((), ("k8s",), ("compose",))], ["standard up", "standard up", "anderes up"])
        (r / "5.testcompose").unlink()
        self.assertEqual((go("start", "compose").returncode, go("start", "x").returncode), (5, 2))

    def test_without_setup_nothing_breaks(self):
        r = subprocess.run(["sh", "-c", agent_scripts.HELPERS["tinyops-env"], "tinyops-env", "test", "start"], capture_output=True, text=True,
                           env=dict(os.environ, TINYOPS_RUN_DIR=str(self.d), TINYOPS_RUN_ID="5"))
        self.assertEqual(r.returncode, 5)
        self.app.testenv(self.rid, "down")
        self.state("gestoppt")
        self.app.cfg["projects"][0].pop("agent_env")
        self.assertFalse(self.app.testenv(self.rid)["ok"])
        with self.assertRaises(UserError):
            self.app.testenv(self.rid, "up")
        self.svc.remove(self.rid)


@unittest.skipUnless(HAVE_TMUX, "tmux fehlt")
class OverSsh(unittest.TestCase):
    """Agenten-Rechner über SSH: das Programm (hier helm) liegt nur im PATH der Login-Shell dort, der Kontext kommt aus der Verbindung."""
    def test_helm_on_the_agent_machine(self):
        env = Env(self)
        env.fake("helm", 'echo "helm $@" >> "$HOME/helm.log"; echo ok\n')
        c = cfg(env, command="tinyops-env test start; tinyops-env test status")
        c["connections"][0]["kube"] = KUBE
        svc = service(env, c)
        env.fake("docker", 'echo "docker $@" >> "$HOME/helm.log"\n')
        entry = dict(testspot.KINDS["helm"], kind="helm", image="reg.ch/app")
        spot = testspot.Spot(svc.store.agent_run, svc.chain, lambda r: entry, lambda r: svc.conns()[svc.agent(r["agent"])["connection"]].get("kube"),
                             lambda r, sc, t: svc._sh(svc.agent(r["agent"]), svc.conn_of(svc.agent(r["agent"])), sc, r["id"], timeout=t), lambda *a, **k: None, str, svc.store.kv_get, svc.store.kv_set)
        svc.run_files = lambda r: {testspot.FILE: spot.text(svc.store.agent_run(r["id"]))}
        rid = svc.assign("a1", "T-1", 7, "", "t")
        svc.start(rid, "x")
        self.assertTrue(wait_for(lambda: (svc.poll(force=True), svc.store.agent_run(rid)["status"] != "läuft")[1]))
        log = env.remote / "helm.log"
        self.assertIn("helm --kube-context dev/agent --namespace dlp-agent upgrade --install ti-t-1-%d ./helm" % rid, log.read_text(), svc.tail(rid))
        self.assertIn("läuft", svc.tail(rid))
        self.assertEqual(spot.state(rid)["state"], "läuft")
        self.assertTrue(spot.left(svc.store.agent_run(rid)))
        spot.do(rid, "down")
        self.assertTrue(wait_for(lambda: spot.state(rid)["state"] == "gestoppt"))
        self.assertIn("uninstall ti-t-1-%d" % rid, log.read_text())


class Settings(unittest.TestCase):
    def test_roundtrip(self):
        cur = {"gitlab_url": "https://g", "projects": [{"id": 1, "name": "p"}]}
        form = {"gitlab": {"url": "https://g"}, "projects": [{"id": 1, "name": "p", "agent_env": dict(testspot.KINDS["helm"], kind="helm", image="reg.ch/app")}], "kube": {"context": "me", "namespace": "ich"},
                "connections": [{"name": "vm", "host": "h", "kube": KUBE}]}
        new, err = settings.build_config(cur, form)
        self.assertEqual({k: v for k, v in err.items() if "kube" in k or k == "projects"}, {})
        self.assertEqual((new["kube"], new["connections"][0]["kube"], new["projects"][0]["agent_env"]["kind"]), ({"context": "me", "namespace": "ich"}, KUBE, "helm"))
        v = settings.view(new, None)
        self.assertEqual((v["kube"]["namespace"], v["projects"][0]["agent_env"]["kind"]), ("ich", "helm"))
        self.assertTrue(json.dumps(v["test_kinds"]))


if __name__ == "__main__":
    unittest.main()
