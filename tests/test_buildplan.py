"""2026.53.8: Bauplan (buildplan.py): Prüfung der Antwort eines Agenten und die Befehle daraus, mit echten Git-Repos und Ersatzprogrammen."""
import copy
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import buildplan  # noqa: E402
import testspot  # noqa: E402
from common import UserError  # noqa: E402

KUBE = {"context": "dev", "namespace": "ns-test"}
PLAN = {
    "project": "app", "maven": {"dir": ".", "goals": ["package"], "args": ["-DskipTests"]}, "depends_on": ["../parent", "../framework"],
    "images": [{"name": "web", "image": "reg.example.ch/t/web", "dockerfile": "docker/web/Dockerfile", "args": {"JAR": "a b.jar"}}, {"name": "job", "image": "reg.example.ch/t/job"}],
    "k8s": {"releases": [{"name": "web", "chart": "../env/charts/web", "values": ["../env/charts/web/dev.yaml"], "set": {"image.repository": "{repo:web}", "image.tag": "{pin:web}", "host": "{name}.example.ch", "on": True}},
                         {"name": "job", "chart": "charts/job", "set": {"image.repository": "{repo:job}", "image.tag": "{tag}"}}], "url": "https://{name}.example.ch"},
    "compose": {"files": ["docker/compose.yml"], "services": {"web": "web"}, "ports": {"web": 8080}, "url": "http://localhost:{port:web}"}}


def plan(**kw):
    p = copy.deepcopy(PLAN)
    p.update(kw)
    return p


class Rules(unittest.TestCase):
    def bad(self, word="", **kw):
        got, err = buildplan.clean(plan(**kw))
        self.assertIsNone(got, kw)
        self.assertIn(word, err)

    def test_prompt_example_is_accepted(self):
        got = buildplan.read_answer("Text davor\n" + (ROOT / "prompts" / "build-analysis.md").read_text(encoding="utf-8"))
        self.assertEqual([(p["project"], p["error"]) for p in got["projects"]], [("shop-app", "")])
        p = got["projects"][0]["plan"]
        self.assertEqual(p["images"][0]["image"], "harbor.example.ch/shop-test/shop-backend")
        self.assertEqual(p["tag"], "{ticket}-SNAPSHOT")
        self.assertNotIn("hints", p)
        self.assertEqual(len(got["open"]), 1)

    def test_clean_is_stable(self):
        a, err = buildplan.clean(PLAN)
        self.assertEqual(err, "")
        self.assertEqual(buildplan.clean(json.loads(json.dumps(a)))[0], a)

    def test_refuses(self):
        img = PLAN["images"][0]
        self.bad("deploy", maven={"goals": ["deploy"]})
        self.bad("Argument", maven={"args": ["-Dx=$(id)"]})
        self.bad("Argument", maven={"args": ["; rm"]})
        self.bad("Zugangsdaten", maven={"args": ["-Ddb.password=x"]})
        self.bad("lokale", maven={"args": ["-Dmaven.repo.local=/x"]})
        self.bad("Repos daneben", depends_on=["parent"])
        self.bad("", depends_on=["../../etc"])
        self.bad("", depends_on=["../.."])
        for f in ("/etc/x", "a/../../b", "../x/../../y", "a\nb", "-f", "$(id)", "a b"):
            self.bad("", images=[dict(img, dockerfile=f)])
        self.bad("Registry", images=[dict(img, image="team/web")])
        self.bad("", images=[dict(img, image="reg.example.ch/web:latest")])
        self.bad("doppelt", images=[img, img])
        self.bad("ticket", tag="latest")
        k = copy.deepcopy(PLAN["k8s"])
        for s, w in (({"db.password": "geheim"}, "Secret"), ({"x": "{pin:nix}"}, "kein Image"), ({"x": "{foo}"}, "Platzhalter"), ({"a b": "1"}, "Schlüssel"), ({"x": "a\nb"}, "Zeile"), ({"x": []}, "erwartet")):
            k["releases"][0]["set"] = s
            self.bad(w, k8s=k)
        for f, w in (({"from": "../x/a.jar", "to": "a"}, "Pfad"), ({"from": "$(id)", "to": "a"}, "Pfad"), ({"from": "a.jar", "to": "../a"}, "to"), ({"from": "a.jar"}, "to"), ({"from": "a.jar", "to": "."}, "to"),
                     ({"from": "a.jar", "to": "a", "replace": [{"in": "a", "find": "a\nb", "with": ""}]}, "Zeile")):
            self.bad(w, images=[dict(img, files=[f])])
        self.bad("modules", maven={"args": ["-pl=x"]})
        k["releases"][0]["set"] = {"image.repository": "{repo:web}"}
        self.bad("Image ohne Tag", k8s=k)
        self.bad("ist kein Image", compose=dict(PLAN["compose"], services={"web": "nix"}))
        self.bad("nicht unter ports", compose=dict(PLAN["compose"], ports={}))
        self.bad("weder", k8s=None, compose=None)
        for x in (None, [], "x", {"project": "a", "images": "x"}):
            self.assertIsNone(buildplan.clean(x)[0])

    def test_missing_files_are_pointed_out(self):
        got = buildplan.clean(plan(images=[dict(PLAN["images"][0], args={"SRC": "app.jar"}), PLAN["images"][1]]))[0]
        self.assertIn("app.jar", got["hints"][0])

    def test_answer(self):
        for t in ("", "kein json", "{}", '{"schema":"x","projects":[]}', '{"schema":"tinyops-build/1","projects":[]}'):
            with self.assertRaises(UserError):
                buildplan.read_answer(t)
        got = buildplan.read_answer(json.dumps({"schema": buildplan.SCHEMA, "projects": [PLAN, {"project": "kaputt"}, 5]}))
        self.assertEqual([bool(p["plan"]) for p in got["projects"]], [True, False, False])

    def test_names(self):
        p = buildplan.clean(PLAN)[0]
        self.assertEqual(buildplan.tag_of(p, "DLP-12"), "DLP-12-SNAPSHOT")
        self.assertEqual(buildplan.tag_of(p, "a/b c"), "a-b-c-SNAPSHOT")
        self.assertLessEqual(len(buildplan.release_of("X" * 90, 123456, "a" * 20)), 53)
        rx = re.compile(buildplan._ticket_re("DLP-12"), re.I)
        self.assertTrue(rx.search("refs/heads/feature/dlp-12-x"))
        for no in ("refs/heads/DLP-120", "refs/heads/XDLP-12", "refs/heads/main"):
            self.assertFalse(rx.search(no))
        self.assertEqual(buildplan._ticket_re("Ohne Ticket"), "")

    def test_kind_in_settings(self):
        got, err = testspot.clean({"kind": "plan", "plan": PLAN})
        self.assertEqual((err, testspot.targets(got)), ("", ["cluster", "compose"]))
        self.assertEqual(testspot.targets(testspot.clean({"kind": "plan", "plan": plan(default="compose")})[0]), ["compose", "cluster"])
        self.assertTrue(testspot.clean({"kind": "plan", "plan": None})[1])
        with self.assertRaises(UserError):
            testspot.script(got, {}, "DLP-1", 7)
        testspot.script(got, {}, "DLP-1", 7, target="compose")


FAKE = {
    "mvn": '''case "$*" in *-v) echo "Apache Maven ${FAKE_MVN:-3.9.11}"; exit 0;; esac
echo "mvn [$(basename "$PWD")] $*" >> "$CALLS"; [ -z "$FAIL_MVN" ]''',
    "docker": '''echo "docker $*" >> "$CALLS"
case "$*" in
  *"config --services"*) printf 'web\\ndb\\n';;
  build*) for a; do c=$a; done; [ -z "$KEEP" ] || [ -d "$CALLS.d" ] || { mkdir "$CALLS.d"; cp -R "$c" "${CALLS%/*}/kept"; }
    for a; do [ "$v" = -t ] && r=$a; v=$a; done; k=$(echo "$r" | tr /: __); echo "${WHO:-abc}" > "$CALLS.$k"; [ -z "$WHO" ] || sleep 1;;
  "image inspect"*) for a; do l=$a; done; echo "other.example.ch/x@sha256:0"; echo "${l%:*}@sha256:$(cat "$CALLS.$(echo "$l" | tr /: __)")";;
  push*) [ -z "$FAIL_PUSH" ];;
esac''',
    "helm": '''echo "helm $*" >> "$CALLS"
case "$*" in
  *"dependency list"*) for a; do d=$a; done; echo "NAME VERSION REPOSITORY STATUS"; for n in $(sed -n 's/^- name: //p' "$d/Chart.yaml"); do [ -d "$d/charts/$n" ] && echo "$n 1 unpacked" || echo "$n 1 missing"; done; exit 0;;
  *" template "*) echo "metadata: {name: a, namespace: ${NS:-ns-test}}"; exit 0;;
esac
case "$*" in *uninstall*) echo "release: not found"; exit 1;; *upgrade*) for a; do [ -f "$a/Chart.yaml" ] && cat "$a/Chart.yaml" >> "$CALLS"; done;; esac; true''',
    "kubectl": '''echo "kubectl $*" >> "$CALLS"; case "$*" in *" create --dry-run=client "*) m=$(cat); case "$m" in *"namespace: ns-test}"*) echo configmap/a; echo "Warning: alt" >&2; exit 0;; *) echo "error: the namespace from the provided object \"dev\" does not match the namespace \"ns-test\"." >&2; exit 1;; esac;; esac
[ -z "$FAIL_K" ] || exit 1; case "$*" in *"-o name"*) echo deployment.apps/job;; esac''',
}


@unittest.skipUnless(shutil.which("git"), "git fehlt")
class Runs(unittest.TestCase):
    """Die erzeugten Skripte laufen wirklich."""

    def setUp(self):
        self.t = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.t, True)
        (self.t / "bin").mkdir()
        (self.t / "home").mkdir()
        (self.t / "runs").mkdir()
        for n, body in FAKE.items():
            (self.t / "bin" / n).write_text("#!/bin/sh\n" + body + "\n")
            (self.t / "bin" / n).chmod(0o755)
        self.repo("app", {"docker/web/Dockerfile": "x", "Dockerfile": "x", "charts/job/Chart.yaml": "name: job\n", "docker/compose.yml": "x"})
        self.repo("parent", {"pom.xml": "p"}, "feature/DLP-12-x")
        self.repo("framework", {"pom.xml": "f"}, "DLP-120")
        self.repo("env", {"charts/web/Chart.yaml": "name: web\nversion: ${project.version}\n", "charts/web/dev.yaml": "a: 1"})
        self.git("app", "worktree", "add", "-q", "-b", "DLP-12", str(self.t / "wt"))
        self.env = dict(os.environ, PATH="%s:%s" % (self.t / "bin", os.environ["PATH"]), HOME=str(self.t / "home"), SHELL="/bin/false", CALLS=str(self.t / "calls"),
                        TINYOPS_RUN_DIR=str(self.t / "runs"), TE_WD=str(self.t / "wt"))
        self.entry = testspot.clean({"kind": "plan", "plan": PLAN})[0]

    def git(self, repo, *a):
        subprocess.run(["git", "-C", str(self.t / "ws" / repo), "-c", "user.name=t", "-c", "user.email=t@example.ch", *a], check=True, capture_output=True)

    def repo(self, name, files, branch=""):
        d = self.t / "ws" / name
        for f, body in files.items():
            (d / f).parent.mkdir(parents=True, exist_ok=True)
            (d / f).write_text(body)
        subprocess.run(["git", "init", "-q", "-b", "main", str(d)], check=True)
        self.git(name, "add", ".")
        self.git(name, "commit", "-qm", "start")
        if branch:
            self.git(name, "branch", branch)

    def write(self, root, target="cluster"):
        f = self.t / "runs" / ("%d.%s" % (root, testspot.FILES[target]))
        f.write_text(testspot.script(self.entry, KUBE, "DLP-12", root, target=target))
        return f

    def do(self, what, target="cluster", **env):
        f = self.write(7, target)
        c = self.t / "calls"
        c.write_text("")
        r = subprocess.run(["sh", str(f), what], env=dict(self.env, **env), capture_output=True, text=True, timeout=60)
        return r.returncode, r.stdout + r.stderr, c.read_text()

    def test_cluster(self):
        rc, out, calls = self.do("up")
        self.assertEqual(rc, 0, out)
        self.assertRegex(calls, r"mvn \[parent\] -B -ntp -Dmaven.repo.local=\S+te7.m2 -Dmaven.repo.local.tail=\S+/home/.m2/repository \S+ -DskipTests install\n")
        self.assertNotIn("[framework]", calls, "DLP-120 ist nicht DLP-12")
        self.assertRegex(calls, r"mvn \[wt\] .*m2 .*-DskipTests package\n")
        self.assertIn("docker build --build-arg JAR=a b.jar -f %s/wt/docker/web/Dockerfile -t reg.example.ch/t/web:DLP-12-SNAPSHOT" % self.t, calls)
        self.assertIn("docker push reg.example.ch/t/job:DLP-12-SNAPSHOT", calls)
        self.assertIn("helm --kube-context dev --namespace ns-test upgrade --install ti-dlp-12-7-web", calls)
        self.assertIn("--set-string image.tag=DLP-12-SNAPSHOT@sha256:abc", calls)
        self.assertIn("--set-string host=ti-dlp-12-7-web.example.ch --set on=true", calls)
        self.assertIn("version: 0.0.0-DLP-12-SNAPSHOT", calls)
        self.assertNotIn("rollout", calls)
        self.assertLess(calls.index("docker push reg.example.ch/t/job"), calls.index("upgrade"))
        self.assertLess(calls.rindex("--dry-run=client"), calls.index("--wait"), "erst alles rendern, dann das erste Release")
        self.assertIn("https://ti-dlp-12-7-web.example.ch", out)
        rc, out, calls = self.do("up")                  # erneut: {tag} ohne Digest braucht neue Pods
        self.assertEqual(rc, 0, out)
        self.assertIn("rollout restart deployment.apps/job", calls)
        self.assertEqual(calls.count("rollout restart"), 1)
        rc, out, calls = self.do("up", FAIL_K="1")
        self.assertNotEqual(rc, 0, "ohne Neustart liefe der alte Stand weiter")
        self.assertIn("Neustart der Pods", out)
        rc, out, calls = self.do("down")
        self.assertEqual(rc, 0, out)
        self.assertLess(calls.index("uninstall ti-dlp-12-7-job"), calls.index("uninstall ti-dlp-12-7-web"))
        self.assertIn("docker image rm reg.example.ch/t/web:DLP-12-SNAPSHOT", calls)
        self.assertEqual([p.name for p in (self.t / "runs").iterdir() if p.name.startswith("te7.") and p.suffix not in (".state", ".log")], [])
        wts = subprocess.run(["git", "-C", str(self.t / "ws/env"), "worktree", "list"], capture_output=True, text=True).stdout
        self.assertEqual(len(wts.splitlines()), 1, wts)

    def test_two_runs_of_a_ticket_keep_their_images(self):
        """Gleicher Tag, gleicher Rechner: jeder rollt sein eigenes Image aus, und Stoppen nimmt dem anderen nichts weg."""
        calls = self.t / "calls"
        (self.t / "runs" / "app-DLP-12-SNAPSHOT.bau").mkdir()
        (self.t / "runs" / "app-DLP-12-SNAPSHOT.bau" / "pid").write_text("999999999")       # verwaist: hält niemanden auf
        ps = [subprocess.Popen(["sh", str(self.write(n)), "up"], env=dict(self.env, WHO="von%d" % n), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True) for n in (7, 8)]
        outs = [p.communicate(timeout=90)[0] for p in ps]
        self.assertEqual([p.returncode for p in ps], [0, 0], outs)
        text = calls.read_text()
        for n in (7, 8):
            self.assertRegex(text, r"--install ti-dlp-12-%d-web .*image.tag=DLP-12-SNAPSHOT@sha256:von%d " % (n, n))
        self.assertEqual(list((self.t / "runs").glob("*.bau*")), [])
        self.assertNotIn("docker image rm", self.do("down")[2])
        calls.write_text("")
        subprocess.run(["sh", str(self.write(8)), "down"], env=self.env, check=True, capture_output=True)
        self.assertIn("docker image rm reg.example.ch/t/web:DLP-12-SNAPSHOT", calls.read_text())

    def test_failures_keep_what_runs(self):
        self.assertEqual(self.do("up")[0], 0)
        for env in ({"FAIL_MVN": "1"}, {"FAIL_PUSH": "1"}):
            rc, out, calls = self.do("up", **env)
            self.assertNotEqual(rc, 0)
            self.assertIn("Der bisherige Stand läuft weiter", out)
            self.assertNotIn("upgrade", calls)
        rc, out, _ = self.do("up", "compose")
        self.assertEqual(rc, 6, out)                    # anderes Ziel: zuerst stoppen

    def test_old_maven_never_writes_to_the_home_repo(self):
        rc, out, calls = self.do("up", FAKE_MVN="3.8.7")
        self.assertNotEqual(rc, 0)
        self.assertIn("Maven 3.9", out)
        self.assertNotIn("install", calls)

    def test_compose_never_pushes(self):
        rc, out, calls = self.do("up", "compose")
        self.assertEqual(rc, 0, out)
        self.assertNotIn("docker push", calls)
        self.assertNotIn("helm", calls)
        self.assertRegex(calls, r"docker compose -p ti-dlp-12-7-dc -f \S+/docker/compose.yml -f \S+te7.compose.yml up -d --remove-orphans --wait")
        y = (self.t / "runs" / "te7.compose.yml").read_text()
        self.assertEqual(y, 'services:\n  web:\n    container_name: !reset null\n    image: "reg.example.ch/t/web:DLP-12-SNAPSHOT"\n    build: !reset null\n    pull_policy: never\n'
                            '    ports: !override\n      - "127.0.0.1:14070:8080"\n  db:\n    container_name: !reset null\n    ports: !reset []\n')
        self.assertIn("http://localhost:14070", out)
        rc, out, calls = self.do("down", "compose")
        self.assertEqual(rc, 0, out)
        self.assertIn("docker compose -p ti-dlp-12-7-dc down -v --remove-orphans", calls)

    def test_export_finds_the_neighbours(self):
        """Ein Export hat ein eigenes Git unter .tinyops-wt; die Repos daneben liegen neben dem ursprünglichen Repo."""
        import agent_scripts
        sc = agent_scripts.prepare_script("export", '"%s/ws/app"' % self.t, '"%s/ws"' % self.t, 9, "x", "main", ["."])
        r = subprocess.run(["sh", "-c", 'R="%s/runs"; ID=9; %s' % (self.t, sc)], capture_output=True, text=True, env=self.env)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.env["TE_WD"] = str(self.t / "ws" / ".tinyops-wt" / "9")
        rc, out, calls = self.do("up")
        self.assertEqual(rc, 0, out)
        self.assertIn("mvn [parent]", calls)

    def test_never_outside_the_namespace(self):
        """Ein Chart mit festem Namespace: Abbruch, bevor etwas startet; der bisherige Stand bleibt."""
        self.assertEqual(self.do("up")[0], 0)
        rc, out, calls = self.do("up", NS="dev")
        self.assertNotEqual(rc, 0)
        self.assertIn('object "dev"', out)
        self.assertIn("Namespace prüfen (ti-dlp-12-7-web)", out)
        self.assertIn("kubectl --context dev --namespace ns-test create --dry-run=client", calls)
        self.assertIn("Der bisherige Stand läuft weiter", out)
        self.assertNotIn("--wait", calls)

    def real(self):
        """Aufbau wie in einem grossen Maven-Projekt: umbenannte Artefakte, Archiv im Archiv, gemeinsamer Tag, Charts mit POM-Eigenschaften."""
        import zipfile
        wt = self.t / "wt"
        for f, body in {"be/target/be-1.0-exec.jar": "exec", "be/target/be-1.0-exec-sources.jar": "src", "docker/be/Dockerfile": "x", "docker/be/entry.sh": "e"}.items():
            (wt / f).parent.mkdir(parents=True, exist_ok=True)
            (wt / f).write_text(body)
        with zipfile.ZipFile(wt / "be/target/be-1.0-tests.jar", "w") as z:
            z.writestr("application-t.yml", "p: classpath:/a.b|c&d\nq: axb\n")
            z.writestr("testdata/x.csv", "1")
            z.writestr("Weg.class", "0")
        self.repo("env", {"pom.xml": "<p><version>9</version><helm.chart.version>1.2.${project.version}</helm.chart.version></p>",
                          "charts/app/Chart.yaml": "name: app\nversion: ${helm.chart.version}\ndependencies:\n- name: msg\n", "charts/app/values.yaml": "u: ${DB_URL} ${server.port}\n",
                          "charts/app/charts/sub/Chart.yaml": "name: sub\nappVersion: ${project.version}\n", "charts/msg/Chart.yaml": "name: msg\nversion: ${project.version}\n"})
        files = [{"from": "be/target/be-*-exec*.jar", "not": ["*-sources.jar"], "to": "app.jar"},
                 {"from": "be/target/be-*-tests.jar", "to": ".", "extract": ["*.yml", "testdata/*"], "replace": [{"in": "*.yml", "find": "classpath:/a.b|c&d", "with": "file:/x|&\\1"}]}]
        p = {"project": "app", "maven": {"goals": ["clean", "install"], "args": ["-am"], "modules": ["be"]}, "images": [
                {"name": "be", "image": "reg.example.ch/t/be", "dockerfile": "docker/be/Dockerfile", "context": "docker/be", "args": {"SRC": "app.jar"}, "files": files},
                {"name": "db", "image": "reg.example.ch/t/db"}],
             "k8s": {"releases": [{"name": "app", "chart": "../env/charts/app", "set": {"be.repo": "{repo:be}", "be.db": "{repo:db}", "be.tag": "{build}"}}]}}
        self.entry, err = testspot.clean({"kind": "plan", "plan": p})
        self.assertEqual(err, "")
        self.assertNotIn("hints", self.entry["plan"])
        return p

    def test_like_a_real_project(self):
        self.real()
        rc, out, calls = self.do("up", KEEP="1")
        self.assertEqual(rc, 0, out)
        self.assertRegex(calls, r"mvn \[wt\] .*te7.m2 .* -pl be -am clean install")
        kept = self.t / "kept"
        self.assertEqual(sorted(str(f.relative_to(kept)) for f in kept.rglob("*") if f.is_file()), ["Dockerfile", "app.jar", "application-t.yml", "entry.sh", "testdata/x.csv"])
        self.assertEqual((kept / "app.jar").read_text(), "exec")
        self.assertEqual((kept / "application-t.yml").read_text(), "p: file:/x|&\\1\nq: axb\n")
        self.assertFalse((self.t / "wt/docker/be/app.jar").exists(), "der Worktree bleibt sauber")
        tags = set(re.findall(r"docker push reg.example.ch/t/(?:be|db):(DLP-12-SNAPSHOT-[0-9]{12})", calls))
        self.assertEqual(len(tags), 1, calls)
        self.assertIn("--set-string be.tag=%s" % tags.pop(), calls)
        env = self.t / "runs/te7.src/env/charts"
        self.assertIn("version: 1.2.0.0.0-DLP-12-SNAPSHOT", (env / "app/Chart.yaml").read_text())
        self.assertIn("0.0.0-DLP-12-SNAPSHOT", (env / "app/charts/sub/Chart.yaml").read_text())
        self.assertIn("0.0.0-DLP-12-SNAPSHOT", (env / "app/charts/msg/Chart.yaml").read_text())
        self.assertEqual((env / "app/values.yaml").read_text(), "u: ${DB_URL} ${server.port}\n", "Platzhalter der Anwendung bleiben")
        self.assertIn("image rm reg.example.ch/t/be:DLP-12-SNAPSHOT-", self.do("down")[2])

    def test_files_must_be_clear(self):
        p = self.real()
        for change, word in (({"not": []}, "Mehrere passen"), ({"from": "be/target/nix-*.jar"}, "Nichts passt")):
            q = copy.deepcopy(p)
            q["images"][0]["files"][0].update(change)
            self.entry = testspot.clean({"kind": "plan", "plan": q})[0]
            rc, out, calls = self.do("up")
            self.assertNotEqual(rc, 0)
            self.assertIn(word, out)
            self.assertNotIn("docker build", calls)

    def test_missing_neighbour_is_named(self):
        shutil.rmtree(self.t / "ws" / "env")
        rc, out, calls = self.do("up")
        self.assertNotEqual(rc, 0)
        self.assertIn("Repo env finden", out)

    @unittest.skipUnless(shutil.which("docker") and subprocess.run(["docker", "compose", "version"], capture_output=True).returncode == 0, "docker compose fehlt")
    def test_override_is_valid_compose(self):
        self.assertEqual(self.do("up", "compose")[0], 0)
        f = self.t / "c.yml"
        f.write_text("services:\n  web:\n    build: .\n    container_name: fix\n    ports: ['8080:8080', '9:9']\n  db:\n    image: x\n    ports: ['5432:5432']\n")
        r = subprocess.run(["docker", "compose", "-f", str(f), "-f", str(self.t / "runs/te7.compose.yml"), "config", "--format", "json"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        s = json.loads(r.stdout)["services"]
        self.assertNotIn("container_name", s["web"])
        self.assertNotIn("build", s["web"])
        self.assertEqual([(p["host_ip"], p["published"], p["target"]) for p in s["web"]["ports"]], [("127.0.0.1", "14070", 8080)])
        self.assertFalse(s["db"].get("ports"))


if __name__ == "__main__":
    unittest.main()
