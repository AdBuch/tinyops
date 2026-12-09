"""0.49: Universen (universe.py, area_universe.py), «Was sich für dich ändert» nach einem Update, Darstellung (Hell, Dunkel, Bahnhof)."""
import json
import os
import re
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import universe  # noqa: E402

SPRING = """<component name="ProjectRunConfigurationManager">
  <configuration default="false" name="Backend" type="SpringBootApplicationConfigurationType" factoryName="Spring Boot">
    <option name="ACTIVE_PROFILES" value="local" />
    <envs><env name="APPLICATION_DIR" value="$PROJECT_DIR$/../shop-core/data" /><env name="BROKER" value="tcp://localhost:61616" /></envs>
    <module name="shop-app" />
    <option name="SPRING_BOOT_MAIN_CLASS" value="ch.example.shop.App" />
    <option name="VM_PARAMETERS" value="-Xmx1g -Dspring.config.additional-location=file:$MODULE_DIR$/profiles/" />
    <method v="2"><option name="Make" enabled="true" /></method>
  </configuration>
</component>
"""
NPM = """<component name="ProjectRunConfigurationManager">
  <configuration default="false" name="Frontend" type="js.build_tools.npm">
    <package-json value="$PROJECT_DIR$/../shop-web/package.json" />
    <command value="run" />
    <scripts><script value="start" /></scripts>
    <node-interpreter value="project" />
    <envs />
    <method v="2" />
  </configuration>
</component>
"""
MAIL = """<component name="ProjectRunConfigurationManager">
  <configuration default="false" name="Mail-Server" type="Application" factoryName="Application">
    <option name="MAIN_CLASS_NAME" value="ch.example.mail.MailMain" />
    <module name="shop-mail" />
    <option name="VM_PARAMETERS" value="-Dworking.directory=$MODULE_DIR$" />
    <method v="2"><option name="Make" enabled="true" /></method>
  </configuration>
</component>
"""
OTHER = """<component name="ProjectRunConfigurationManager">
  <configuration default="false" name="Nur lokal" type="Application"><option name="MAIN_CLASS_NAME" value="X" /><method v="2" /></configuration>
</component>
"""
COMPOSE = """services:
  postgres:
    image: postgres:16
    container_name: shop-postgres
    ports:
      - "5432:5432"
  activemq:
    image: apache/activemq-classic:5.18.3
    container_name: shop-amq
    ports:
      - "61616:61616"
      - "8161:8161"
    depends_on:
      - postgres
  redis:
    image: redis:7
    ports: ["6379:6379"]
"""


def fake_render(file):
    """Wie `docker compose config --format json` für COMPOSE."""
    return {"name": "shop-core", "services": {
        "postgres": {"image": "postgres:16", "container_name": "shop-postgres", "ports": [{"mode": "ingress", "target": 5432, "published": "5432", "protocol": "tcp"}],
                     "networks": {"default": None}},
        "activemq": {"image": "apache/activemq-classic:5.18.3", "container_name": "shop-amq", "depends_on": {"postgres": {"condition": "service_started"}},
                     "ports": [{"target": 61616, "published": "61616", "protocol": "tcp"}, {"target": 8161, "published": "8161", "protocol": "tcp"}],
                     "networks": {"default": None}},
        "redis": {"image": "redis:7", "ports": [{"target": 6379, "published": "6379", "protocol": "tcp"}], "networks": {"default": None}},
        "builder": {"build": {"context": str(Path(file).parent / "docker"), "dockerfile": "Dockerfile"}, "networks": {"default": None}}},
        "networks": {"default": {"name": "shop-core_default"}}}


def make_ws(base):
    """Ein Arbeitsordner wie im Team: Aggregator shop-universe neben den Repos shop-core, shop-web, shop-mail."""
    w = Path(base) / "work"
    agg = w / "shop-universe"
    (agg / ".idea" / "runConfigurations").mkdir(parents=True)
    (agg / "pom.xml").write_text("<project><modelVersion>4.0.0</modelVersion><packaging>pom</packaging><modules>\n"
                                 "  <module>../shop-core</module>\n  <module>../shop-web</module>\n  <module>../shop-mail</module>\n</modules></project>\n")
    for n, t in (("Backend.xml", SPRING), ("Frontend.xml", NPM), ("Mail_Server.xml", MAIL), ("Nur_lokal.xml", OTHER)):
        (agg / ".idea" / "runConfigurations" / n).write_text(t)
    (agg / ".idea" / "misc.xml").write_text('<project><component name="X" path="$PROJECT_DIR$/../shop-core/x" /></project>')
    (agg / ".idea" / "workspace.xml").write_text("<persönlich/>")
    (agg / ".idea" / "shop-universe.iml").write_text("<module/>")
    app = w / "shop-core" / "shop-app"
    (app / "src" / "main" / "resources").mkdir(parents=True)
    (w / "shop-core" / "pom.xml").write_text("<project/>")
    (app / "pom.xml").write_text("<project/>")
    (app / "src" / "main" / "resources" / "application.yml").write_text("server:\n  port: 8088\nspring:\n  datasource:\n    url: jdbc:h2:mem:x\n")
    (app / "profiles").mkdir()
    (app / "profiles" / "application-local.yml").write_text(
        "spring:\n  datasource:\n    url: jdbc:postgresql://localhost:5432/shop  # lokal\n  activemq:\n    broker-url: tcp://localhost:61616\n"
        "  data:\n    redis:\n      host: localhost\n      port: 6379\n")
    (w / "shop-core" / "docker-compose.yml").write_text(COMPOSE)
    web = w / "shop-web"
    web.mkdir()
    (web / "pom.xml").write_text("<project/>")
    (web / "package.json").write_text("{}")
    (web / "proxy.conf.json").write_text(json.dumps({"/api": {"target": "http://localhost:8088", "secure": False}}))
    mail = w / "shop-mail"
    (mail / "conf").mkdir(parents=True)
    (mail / "pom.xml").write_text("<project/>")
    (mail / "conf" / "smtpserver.xml").write_text("<smtpservers><smtpserver><bind>0.0.0.0:2525</bind></smtpserver></smtpservers>\n")
    (mail / "conf" / "activemq.properties").write_text("broker=tcp://localhost:61616\n")
    (mail / "conf" / "logo.bin").write_bytes(b"\xff\xfe\x00\x01")
    return w, agg


class Templates(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.w, self.agg = make_ws(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_find_and_read(self):
        self.assertEqual(universe.find_templates([str(self.w)]), [str(self.agg)])
        self.assertFalse(universe.is_template(self.w / "shop-core"))
        info = universe.template_info(self.agg)
        self.assertEqual(info["repos"], ["shop-core", "shop-web", "shop-mail"])
        kinds = {c["name"]: c["kind"] for c in info["configs"]}
        self.assertEqual(kinds, {"Backend": "spring", "Frontend": "npm", "Mail-Server": "app", "Nur lokal": "app"})
        self.assertEqual(info["compose"][0]["services"], ["postgres", "activemq", "redis"])
        self.assertEqual(next(c for c in info["configs"] if c["name"] == "Backend")["profiles"], ["local"])

    def test_spring_props(self):
        v = universe.spring_props(str(self.w / "shop-core" / "shop-app"), ["local"])
        self.assertEqual(v["server.port"], "8088")
        self.assertEqual(v["spring.datasource.url"], "jdbc:postgresql://localhost:5432/shop")
        self.assertEqual(v["spring.data.redis.port"], "6379")

    def test_flatten_props(self):
        self.assertEqual(universe.flatten_props("# x\na.b = 1\nc:2\n"), {"a.b": "1", "c": "2"})


class Plan(unittest.TestCase):
    VAR = {"configs": ["Backend", "Frontend", "Mail-Server", "Gibt es nicht"], "profiles": ["postgres"],
           "compose": [{"file": "", "services": ["activemq", "redis"]}]}

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.w, self.agg = make_ws(self.tmp.name)
        self.wt = self.w / ".tinyops-wt" / "shop-core-mr12-abcdef12"
        (self.wt / "shop-app" / "profiles").mkdir(parents=True)
        (self.wt / "shop-app" / "pom.xml").write_text("<project/>")
        (self.wt / "shop-app" / "src" / "main" / "resources").mkdir(parents=True)
        (self.wt / "shop-app" / "src" / "main" / "resources" / "application.yml").write_text("server:\n  port: 8088\n")
        (self.wt / "shop-app" / "profiles" / "application-local.yml").write_text(
            "spring:\n  datasource:\n    url: jdbc:postgresql://localhost:5432/shop\n  activemq:\n    broker-url: tcp://localhost:61616\n")
        self.udir = self.w / ".tinyops-wt" / "u-shop-12"
        var = json.loads(json.dumps(self.VAR))
        var["compose"][0]["file"] = str(self.w / "shop-core" / "docker-compose.yml")
        self.p = universe.plan(self.agg, self.udir, "shop-12", "shop-12 · Mailhandler", 1, var, swap={"shop-core": str(self.wt)}, render=fake_render)
        self.f = self.p["files"]

    def tearDown(self):
        self.tmp.cleanup()

    def test_pom_swaps_ticket_repo(self):
        mods = universe.modules_of(self.f["pom.xml"])
        self.assertEqual(mods, ["../shop-core-mr12-abcdef12", "../../shop-web", "../../shop-mail"])
        p2 = universe.plan(self.agg, self.udir, "shop-12", "t", 1, {"configs": []}, drop=["shop-mail"])
        self.assertEqual(universe.modules_of(p2["files"]["pom.xml"]), ["../../shop-core", "../../shop-web"])

    def test_idea_copied_without_personal_files(self):
        self.assertNotIn(".idea/workspace.xml", self.f)
        self.assertFalse(any(k.endswith(".iml") for k in self.f))
        self.assertIn("$PROJECT_DIR$/../shop-core-mr12-abcdef12/x", self.f[".idea/misc.xml"])
        self.assertEqual(self.f[".idea/.name"], "shop-12 · Mailhandler\n")
        names = sorted(k for k in self.f if k.startswith(".idea/runConfigurations/"))
        self.assertNotIn(".idea/runConfigurations/tinyops_Nur_lokal.xml", names)
        self.assertIn(".idea/runConfigurations/tinyops_Universum_starten.xml", names)
        self.assertIn(".idea/runConfigurations/tinyops_Umsysteme_hoch.xml", names)
        self.assertTrue(any("Gibt es nicht" in w for w in self.p["warnings"]))

    def test_ports_are_in_the_block_and_unique(self):
        lo, hi = universe.ports_of(1)
        ports = [x["port"] for x in self.p["ports"]]
        self.assertEqual(len(ports), len(set(ports)))
        self.assertTrue(all(lo <= x <= hi for x in ports), ports)

    def test_compose_only_chosen_with_deps(self):
        c = json.loads(self.f["compose.yaml"])
        self.assertEqual(sorted(c["services"]), ["activemq", "postgres", "redis"])
        for s in c["services"].values():
            self.assertNotIn("container_name", s)
            for p in s.get("ports") or []:
                self.assertEqual(p["host_ip"], "127.0.0.1")
                self.assertNotIn(p["published"], ("5432", "61616", "6379", "8161"))
        self.assertNotIn("name", c["networks"]["default"])
        up = self.f[".idea/runConfigurations/tinyops_Umsysteme_hoch.xml"]
        self.assertIn("docker compose -p tinyops-shop-12 -f $PROJECT_DIR$/compose.yaml up -d --wait", up)

    def _cfg(self, name):
        return ET.fromstring(self.f[".idea/runConfigurations/" + universe.cfg_file(name)]).find("configuration")

    def test_spring_config(self):
        c = self._cfg("Backend")
        self.assertEqual(universe._opt(c, "ACTIVE_PROFILES"), "local,postgres,tinyops")
        vm = universe._opt(c, "VM_PARAMETERS")
        self.assertIn("-Dspring.config.additional-location=file:$MODULE_DIR$/profiles/,optional:file:$PROJECT_DIR$/spring/", vm)
        envs = {e.get("name"): e.get("value") for e in c.iter("env")}
        port = next(x["port"] for x in self.p["ports"] if x["name"] == "Backend")
        self.assertEqual(envs["SERVER_PORT"], str(port))
        amq = next(x["port"] for x in self.p["ports"] if x["name"] == "activemq:61616")
        self.assertEqual(envs["BROKER"], "tcp://localhost:%d" % amq)
        self.assertEqual(envs["APPLICATION_DIR"], "$PROJECT_DIR$/../shop-core-mr12-abcdef12/data")
        first = c.find("method").find("option")
        self.assertEqual(first.get("run_configuration_name"), "tinyops · Umsysteme hoch")
        prof = self.f["spring/application-tinyops.properties"]
        self.assertIn("spring.activemq.broker-url=tcp://localhost:%d" % amq, prof)
        pg = next(x["port"] for x in self.p["ports"] if x["name"] == "postgres:5432")
        self.assertIn("spring.datasource.url=jdbc:postgresql://localhost:%d/shop" % pg, prof)

    def test_npm_and_proxy(self):
        c = self._cfg("Frontend")
        args = c.find("arguments").get("value")
        port = next(x["port"] for x in self.p["ports"] if x["name"] == "Frontend")
        self.assertIn("-- --port %d --proxy-config $PROJECT_DIR$/fe/frontend/proxy.conf.json" % port, args)
        be = next(x["port"] for x in self.p["ports"] if x["name"] == "Backend")
        self.assertEqual(json.loads(self.f["fe/frontend/proxy.conf.json"])["/api"]["target"], "http://localhost:%d" % be)
        self.assertEqual(c.find("package-json").get("value"), "$PROJECT_DIR$/../../shop-web/package.json")

    def test_mail_conf_copied_with_ports(self):
        c = self._cfg("Mail-Server")
        self.assertIn("-Dworking.directory=$PROJECT_DIR$/wd/mail-server", universe._opt(c, "VM_PARAMETERS"))
        smtp = self.f["wd/mail-server/conf/smtpserver.xml"]
        self.assertNotIn(":2525<", smtp)
        self.assertRegex(smtp, r"<bind>0\.0\.0\.0:2\d{4}</bind>")
        amq = next(x["port"] for x in self.p["ports"] if x["name"] == "activemq:61616")
        self.assertIn("tcp://localhost:%d" % amq, self.f["wd/mail-server/conf/activemq.properties"])
        self.assertTrue(any(d.endswith("logo.bin") for _, d in self.p["copies"]))

    def test_env_and_mark(self):
        env = self.f["universe.env"]
        self.assertIn("TINYOPS_UNIVERSE=shop-12", env)
        self.assertRegex(env, r"BACKEND_PORT=2\d{4}   # vorher 8088")
        meta = json.loads(self.f[universe.MARK])
        self.assertEqual(meta["slot"], 1)

    def test_write_and_remove(self):
        universe.write(self.p, self.udir)
        self.assertTrue((self.udir / universe.MARK).is_file())
        self.assertTrue((self.udir / "wd/mail-server/conf/logo.bin").is_file())
        universe.write(self.p, self.udir)                      # neu schreiben geht, es ist unseres
        other = self.w / ".tinyops-wt" / "fremd"
        other.mkdir()
        with self.assertRaises(ValueError):
            universe.write(self.p, other)
        with self.assertRaises(ValueError):
            universe.remove(other)
        with self.assertRaises(ValueError):
            universe.remove(self.agg)
        universe.remove(self.udir)
        self.assertFalse(self.udir.exists())
        self.assertTrue(self.agg.is_dir())

    def test_without_docker(self):
        p = universe.plan(self.agg, self.udir, "shop-12", "t", 1, self.VAR, render=None)
        self.assertNotIn("compose.yaml", p["files"])
        self.assertTrue(any("Compose" in w for w in p["warnings"]))

    def test_bad_name(self):
        with self.assertRaises(ValueError):
            universe.plan(self.agg, self.udir, "Böse Name", "t", 1, self.VAR)


class Area(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        import server
        self.server = server
        self.w, self.agg = make_ws(self.tmp.name)
        self.cfgp = Path(self.tmp.name) / "config.json"
        self.cfgp.write_text(json.dumps({"workspaces": {"roots": [str(self.w)]}, "data_dir": str(Path(self.tmp.name) / "data")}))
        c = server.load_config(str(self.cfgp))
        self.app = server.App(c, False, {}, self.cfgp, watchdog=False)

    def tearDown(self):
        self.tmp.cleanup()

    def test_variants_save_and_create_remove(self):
        import area_universe
        r = self.app.universe_variants({"variants": [{"name": "Backend mit H2", "template": str(self.agg), "configs": ["Backend"], "profiles": ["h2"]}]})
        self.assertEqual(r["variants"][0]["id"], "backend-mit-h2")
        st = self.app.universes()
        self.assertEqual(st["templates"], [str(self.agg)])
        self.app._launch_ide = lambda path: (False, "kein IntelliJ im Test")
        u = self.app.universe_create({"variant": "backend-mit-h2", "name": "Test 1", "source": {"kind": "checkout"}})
        self.assertEqual(u["name"], "test-1")
        self.assertTrue((Path(u["path"]) / universe.MARK).is_file())
        with self.assertRaises(Exception):
            self.app.universe_create({"variant": "backend-mit-h2", "name": "test-1"})
        self.app.universe_create({"variant": "backend-mit-h2", "name": "test-2"})
        self.app.universe_create({"variant": "backend-mit-h2", "name": "test-3"})
        with self.assertRaises(Exception) as e:
            self.app.universe_create({"variant": "backend-mit-h2", "name": "test-4"})
        self.assertIn(str(area_universe.MAX_OPEN), str(e.exception))
        slots = sorted(x["slot"] for x in self.app.universes()["items"])
        self.assertEqual(slots, [0, 1, 2])
        self.app.universe_action("remove", {"name": "test-2"})
        self.assertFalse(Path(u["path"]).with_name("u-test-2").exists())
        self.assertEqual(self.app.universe_create({"variant": "backend-mit-h2", "name": "test-5"})["slot"], 1)
        acts = [a["action"] for a in self.app.audit_log.rows(limit=50)] if hasattr(self.app.audit_log, "rows") else []
        if acts:
            self.assertIn("universe.create", acts)

    def test_variant_errors(self):
        with self.assertRaises(Exception):
            self.app.universe_variants({"variants": [{"name": "", "template": ""}]})

    def test_template_rejects_plain_dir(self):
        with self.assertRaises(Exception):
            self.app.universe_template(str(self.w / "shop-core"))
        self.assertEqual(self.app.universe_template(str(self.agg))["name"], "shop-universe")


class Changed(unittest.TestCase):
    def test_changed_since_reads_changelog(self):
        import area_qa
        obj = area_qa.QaArea.__new__(area_qa.QaArea)
        obj.base = ROOT
        out = obj._changed_since("0.47.0")
        self.assertTrue(out)
        self.assertTrue(all(x["version"] != "0.47.0" for x in out))
        self.assertTrue(all("**" not in x["text"] and "`" not in x["text"] for x in out))


class Routes(unittest.TestCase):
    def test_universe_posts_are_device_gated(self):
        src = (ROOT / "routes.py").read_text(encoding="utf-8")
        self.assertIn('path.startswith("/api/universes/")', src)


if __name__ == "__main__":
    unittest.main()


def _git(cwd, *a):
    import subprocess
    r = subprocess.run(["git", "-C", str(cwd)] + list(a), capture_output=True, text=True)
    assert r.returncode == 0, (a, r.stderr)
    return r.stdout.strip()


def _repo(path, origin=None):
    """Ordner zum Git-Repo machen, mit Namen für Commits; optional mit einem leeren origin daneben."""
    _git(path.parent, "init", "-q", "-b", "develop", str(path))
    _git(path, "config", "user.name", "Test")
    _git(path, "config", "user.email", "test@example.invalid")
    _git(path, "add", "-A")
    _git(path, "commit", "-qm", "start")
    if origin:
        _git(origin.parent, "init", "-q", "--bare", str(origin))
        _git(path, "remote", "add", "origin", str(origin))
        _git(path, "push", "-q", "origin", "develop")


class BranchPick(unittest.TestCase):
    """0.49.1: je Repo Branch wählen, Vorwahl nach Muster, Worktree je Branch, Entfernen räumt nur saubere eigene Worktrees."""
    def setUp(self):
        import server
        self.tmp = tempfile.TemporaryDirectory()
        self.w, self.agg = make_ws(self.tmp.name)
        core, web, mail = self.w / "shop-core", self.w / "shop-web", self.w / "shop-mail"
        _repo(core, origin=Path(self.tmp.name) / "origin-core.git")
        _repo(web)
        _repo(mail)
        _git(core, "switch", "-qc", "feature/SHOP-7-remote")         # nur auf origin: lokal wieder weg
        _git(core, "commit", "-q", "--allow-empty", "-m", "remote")
        _git(core, "push", "-q", "origin", "feature/SHOP-7-remote")
        _git(core, "switch", "-q", "develop")
        _git(core, "branch", "-qD", "feature/SHOP-7-remote")
        _git(web, "branch", "feature/SHOP-7")                        # lokal, nicht ausgecheckt
        _git(mail, "switch", "-qc", "bugfix/shop-7")                  # dein Checkout steht schon darauf
        self.cfgp = Path(self.tmp.name) / "config.json"
        self.cfgp.write_text(json.dumps({"workspaces": {"roots": [str(self.w)]}, "data_dir": str(Path(self.tmp.name) / "data")}))
        self.app = server.App(server.load_config(str(self.cfgp)), False, {}, self.cfgp, watchdog=False)
        self.app._launch_ide = lambda path: (False, "kein IntelliJ im Test")

    def tearDown(self):
        self.tmp.cleanup()

    def q(self, **kw):
        return lambda k, d="": kw.get(k, d)

    def test_prepare_preselects_matching_branches(self):
        p = self.app.universe_prepare(self.q(key="SHOP-7"))
        self.assertEqual(p["template"]["name"], "shop-universe")
        rows = {r["name"]: r for r in p["repos"]}
        # 2026.50.2: passende Branches sind ein Vorschlag (suggest); geladen ist ohne Vorlage nichts
        self.assertEqual(rows["shop-core"]["suggest"], "feature/SHOP-7-remote")
        self.assertFalse(next(b for b in rows["shop-core"]["branches"] if b["match"])["local"])
        self.assertEqual(rows["shop-web"]["suggest"], "feature/SHOP-7")
        self.assertEqual(rows["shop-mail"]["suggest"], "bugfix/shop-7")
        self.assertEqual(rows["shop-mail"]["current"], "bugfix/shop-7")
        self.assertTrue(rows["shop-web"]["branches"][0]["match"])        # passende zuerst
        self.assertTrue(all(r["pick"] == {"kind": "release"} for r in p["repos"]))
        p2 = self.app.universe_prepare(self.q(key=""))
        self.assertTrue(all(r["pick"]["kind"] == "release" and not r["suggest"] for r in p2["repos"]))

    def test_pattern_setting(self):
        self.app.universe_variants({"variants": [], "branch_pattern": "feature/{key}"})
        p = self.app.universe_prepare(self.q(key="SHOP-7"))
        rows = {r["name"]: r["suggest"] for r in p["repos"]}
        self.assertEqual(rows, {"shop-web": "feature/SHOP-7", "shop-core": "", "shop-mail": ""})
        self.assertEqual(self.app.universes()["branch_pattern"], "feature/{key}")

    def test_create_with_branches_and_remove(self):
        p = self.app.universe_prepare(self.q(key="SHOP-7"))
        repos = {r["name"]: {"kind": "branch", "ref": r["suggest"]} for r in p["repos"]}     # alle Vorschläge übernommen
        repos["shop-mail"] = {"kind": "release"}
        repos["shop-mail"] = {"kind": "branch", "ref": "bugfix/shop-7"}
        u = self.app.universe_create({"name": "shop-7", "key": "SHOP-7", "template": str(self.agg), "configs": ["Backend"], "profiles": [], "compose": [],
                                      "repos": repos})
        core_wt = self.w / ".tinyops-wt" / "shop-core-u-shop-7"
        web_wt = self.w / ".tinyops-wt" / "shop-web-u-shop-7"
        self.assertEqual(Path(u["swap"]["shop-core"]), core_wt)
        self.assertEqual(Path(u["swap"]["shop-web"]), web_wt)
        self.assertNotIn("shop-mail", u["swap"])                         # Checkout steht schon darauf
        self.assertEqual(_git(core_wt, "rev-parse", "--abbrev-ref", "HEAD"), "feature/SHOP-7-remote")
        self.assertEqual(_git(core_wt, "rev-parse", "--abbrev-ref", "@{u}"), "origin/feature/SHOP-7-remote")
        mods = universe.modules_of((Path(u["path"]) / "pom.xml").read_text())
        self.assertEqual(mods, ["../shop-core-u-shop-7", "../shop-web-u-shop-7", "../../shop-mail"])
        self.assertEqual(u["repos"]["shop-mail"], "bugfix/shop-7")
        (web_wt / "dirty.txt").write_text("x")                           # geänderter Worktree bleibt beim Entfernen
        r = self.app.universe_action("remove", {"name": "shop-7"})
        self.assertFalse(core_wt.exists())
        self.assertTrue(web_wt.exists())
        self.assertEqual(r["kept"], [str(web_wt)])
        self.assertIn("feature/SHOP-7-remote", _git(self.w / "shop-core", "branch", "--list", "feature/SHOP-7-remote"))

    def test_release_drops_module_and_bad_branch(self):
        u = self.app.universe_create({"name": "rel", "template": str(self.agg), "configs": [],
                                      "repos": {"shop-web": {"kind": "release"}, "shop-core": {"kind": "checkout"}, "shop-mail": {"kind": "checkout"}}})
        self.assertEqual(universe.modules_of((Path(u["path"]) / "pom.xml").read_text()), ["../../shop-core", "../../shop-mail"])
        self.assertTrue(any("Keine Run-Config" in w for w in u["warnings"]))
        with self.assertRaises(Exception):
            self.app.universe_create({"name": "bad", "template": str(self.agg), "repos": {"shop-web": {"kind": "branch", "ref": "--upload-pack=x"}}})
        with self.assertRaises(Exception):
            self.app.universe_create({"name": "bad2", "template": str(self.agg), "repos": {"shop-web": {"kind": "branch", "ref": "gibt-es-nicht"}}})

    def test_fetch(self):
        r = self.app.universe_fetch({"template": str(self.agg)})
        self.assertEqual(r["repos"], 3)
        self.assertEqual(len(r["errors"]), 2)                            # web und mail haben kein origin

    def test_compose_file_from_branch(self):
        wt = self.w / ".tinyops-wt" / "x"
        (wt / "sub").mkdir(parents=True)
        (wt / "docker-compose.yml").write_text("services: {}")
        f = str(self.w / "shop-core" / "docker-compose.yml")
        self.assertEqual(universe.remap(f, self.agg, {"shop-core": str(wt)}), str(wt / "docker-compose.yml"))
        self.assertEqual(universe.remap(f, self.agg, {"shop-web": str(wt)}), f)
