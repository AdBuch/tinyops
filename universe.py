"""Universen (0.49): ein Stand zum Testen mit allem, was dazugehört, unter einem Namen.

Ein Universum entsteht aus einem **Vorbild**, einem IntelliJ-Aggregator, wie es ihn schon gibt (ein Ordner mit pom.xml, der die
Geschwister-Repos über `../`-Module einbindet, und mit Run-Configs in `.idea/runConfigurations` oder `.run`). tinyops legt daneben
unter `.tinyops-wt/u-<name>` an:

- `pom.xml`: das Aggregator-POM des Vorbilds, das Repo des Tickets als Worktree eingetauscht, die übrigen Module zeigen auf deine
  Checkouts. Was du als «released» abwählst, fällt heraus; Maven nimmt es dann aus dem Repository.
- `.idea/`: die Projekteinstellungen des Vorbilds (ohne workspace.xml und Module), Fenstername in `.idea/.name`, nur die Run-Configs
  der Variante, umgeschrieben: Pfade, eigener Port je Anwendung (SERVER_PORT), ein Profil `tinyops` zuletzt, das Adressen auf die
  Dienste dieses Universums biegt (`spring/application-tinyops.properties`), Compose vor dem Start, «Universum starten».
- `compose.yaml`: die gewählten Dienste aus den Compose-Dateien der Repos, gerendert, ohne feste Containernamen, mit eigenen Ports.
- `wd/<config>/conf`: Kopien von Konfigurationsordnern (z. B. Apache James), deren Ports auf den Block des Universums umgeschrieben sind.
- `universe.env`: alle Ports und Adressen, für das Terminal (`source universe.env`).
- `.tinyops-universe.json`: woran tinyops erkennt, dass es diesen Ordner angelegt hat. Ohne die Datei löscht es nichts.

Im Repo ändert sich nichts. Reine Funktionen; Dateien schreibt nur `write`, Compose rendert eine hineingereichte Funktion.

2026.50.2: Ist der Aggregator ein eigenes Git-Repo, ist `.tinyops-wt/u-<name>` ein **Worktree des Aggregators** (losgelöst, auf seinem
Stand) statt einer Teilkopie: alles, was im Aggregator liegt, ist da. tinyops schreibt darüber nur, was es umbiegt (`inplace=True`):
Module und Run-Configs zeigen auf die Worktrees der gewählten Repos, nicht gewählte Run-Configs fallen weg (`remove`). Welche Repos
geladen werden, entscheidet `default_picks`: ohne Vorlage keines (Standard «nicht laden»), passende Branches nur als Vorschlag.
"""
import json
import os
import re
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path

MARK = ".tinyops-universe.json"
PORT_BASE, BLOCK, SLOTS = 21000, 40, 100
PROFILE = "tinyops"
COMPOSE_NAMES = re.compile(r"^(docker-)?compose(\.[\w.-]+)?\.ya?ml$")
SKIP_IDEA = {"workspace.xml", "modules.xml", "dataSources.local.xml", "usage.statistics.xml", "tasks.xml", "shelf", "libraries",
             "httpRequests", "runConfigurations", "artifacts", ".name", "sonarlint", "dictionaries", "copilot", "inspectionProfiles"}
NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,40}$")
KNOWN = {1521: "oracle", 1433: "mssql", 5432: "postgres", 3306: "mysql", 6379: "redis", 61616: "activemq", 8161: "activemq-web",
         5672: "amqp", 1025: "smtp", 25: "smtp", 9092: "kafka"}


def slug(s, n=40):
    return re.sub(r"-+", "-", re.sub(r"[^a-z0-9]+", "-", str(s or "").lower())).strip("-")[:n].strip("-") or "u"


def project(name):
    """Name des Compose-Projekts: eigene Container, Netze und Volumes je Universum."""
    return "tinyops-" + name


def ports_of(slot):
    return PORT_BASE + slot * BLOCK, PORT_BASE + (slot + 1) * BLOCK - 1


# -- Vorbilder finden und lesen
def modules_of(pom_text):
    return [m.strip() for m in re.findall(r"<module>\s*([^<]+?)\s*</module>", pom_text or "")]


def is_template(path):
    p = Path(path)
    try:
        pom = (p / "pom.xml").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False
    mods = modules_of(pom)
    has_cfg = (p / ".idea" / "runConfigurations").is_dir() or (p / ".run").is_dir()
    return bool(mods) and any(m.startswith("../") for m in mods) and has_cfg


def find_templates(roots, depth=2):
    """Aggregatoren unter den Ordnern (Workspaces): Ordner mit pom.xml, `../`-Modulen und Run-Configs."""
    out, seen = [], set()
    for r in roots or []:
        base = Path(os.path.expanduser(str(r)))
        if not base.is_dir():
            continue
        stack = [(base, 0)]
        while stack:
            d, lv = stack.pop()
            try:
                kids = sorted(x for x in d.iterdir() if x.is_dir() and not x.name.startswith(".") and x.name not in ("node_modules", "target"))
            except OSError:
                continue
            for k in kids:
                if is_template(k) and str(k) not in seen:
                    seen.add(str(k))
                    out.append(str(k))
                elif lv + 1 < depth:
                    stack.append((k, lv + 1))
    return out


def _opt(cfg, name):
    for o in cfg.findall("option"):
        if o.get("name") == name:
            return o.get("value") or ""
    return ""


def config_files(tpl):
    t = Path(tpl)
    return sorted(t.glob(".idea/runConfigurations/*.xml")) + sorted(t.glob(".run/*.run.xml"))


def read_configs(tpl):
    """Run-Configs des Vorbilds: [{name, type, kind, file, module, main, profiles, vm, envs}]. kind: spring, app, npm, compound, shell, other."""
    out = []
    for f in config_files(tpl):
        try:
            root = ET.parse(str(f)).getroot()
        except (ET.ParseError, OSError):
            continue
        for c in root.iter("configuration"):
            typ = c.get("type") or ""
            kind = ("spring" if "SpringBoot" in typ else "app" if typ == "Application" else "npm" if "npm" in typ else
                    "compound" if "Compound" in typ else "shell" if typ.startswith("Sh") else "debug" if "Remote" in typ else "other")
            mod = c.find("module")
            out.append({"name": c.get("name") or f.stem, "type": typ, "kind": kind, "file": f.name,
                        "module": mod.get("name") if mod is not None else "", "main": _opt(c, "SPRING_BOOT_MAIN_CLASS") or _opt(c, "MAIN_CLASS_NAME"),
                        "profiles": [p for p in re.split(r"[,\s]+", _opt(c, "ACTIVE_PROFILES")) if p],
                        "vm": _opt(c, "VM_PARAMETERS"), "envs": {e.get("name"): e.get("value") or "" for e in c.iter("env") if e.get("name")}})
    return out


def compose_files(repo_dirs, depth=3):
    out = []
    for rd in repo_dirs:
        base = Path(rd)
        if not base.is_dir():
            continue
        for p in sorted(base.rglob("*")):
            rel = p.relative_to(base)
            if len(rel.parts) > depth or any(x in ("node_modules", "target", ".git") or x.startswith(".") for x in rel.parts[:-1]):
                continue
            if p.is_file() and COMPOSE_NAMES.match(p.name):
                out.append(str(p))
    return out


def compose_services(path):
    """Dienste einer Compose-Datei, ohne YAML-Bibliothek: die Schlüssel unter `services:` mit der nächsten Einrückung."""
    try:
        lines = Path(path).read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return []
    out, inside, ind = [], False, None
    for ln in lines:
        if not ln.strip() or ln.lstrip().startswith("#"):
            continue
        lead = len(ln) - len(ln.lstrip(" "))
        if lead == 0:
            inside = ln.rstrip().startswith("services:")
            ind = None
            continue
        if inside:
            m = re.match(r"^( +)([A-Za-z0-9_.-]+):\s*$", ln)
            if m and (ind is None or len(m.group(1)) == ind):
                ind = len(m.group(1))
                out.append(m.group(2))
    return out


def template_info(tpl):
    t = Path(tpl)
    pom = (t / "pom.xml").read_text(encoding="utf-8", errors="replace")
    mods = modules_of(pom)
    repos = [str((t / m).resolve()) for m in mods]
    cf = compose_files([r for r in repos if Path(r).is_dir()])
    return {"path": str(t), "name": t.name, "modules": mods, "repos": [Path(r).name for r in repos],
            "configs": read_configs(tpl), "compose": [{"file": f, "rel": os.path.relpath(f, t.parent), "services": compose_services(f)} for f in cf]}


# -- Spring: Ports und lokale Adressen aus den Profilen lesen (ohne YAML-Bibliothek; genug für Spring-Konfigurationen)
def flatten_yaml(text):
    out, stack = {}, []
    for raw in (text or "").splitlines():
        if not raw.strip() or raw.lstrip().startswith("#") or raw.strip() == "---":
            continue
        if raw.lstrip().startswith("- "):
            continue
        m = re.match(r"^( *)([^:#][^:]*?):(?:\s+(.*?))?\s*$", raw)
        if not m:
            continue
        ind, key, val = len(m.group(1)), m.group(2).strip().strip("'\""), m.group(3)
        while stack and stack[-1][0] >= ind:
            stack.pop()
        full = ".".join([k for _, k in stack] + [key])
        if val is None or val == "" or val in ("|", ">"):
            stack.append((ind, key))
        else:
            v = val.split(" #")[0].strip()
            out[full] = v.strip("'\"")
    return out


def flatten_props(text):
    out = {}
    for ln in (text or "").splitlines():
        ln = ln.strip()
        if not ln or ln.startswith(("#", "!")):
            continue
        m = re.match(r"^([^=:\s]+)\s*[=:]\s*(.*)$", ln)
        if m:
            out[m.group(1)] = m.group(2).strip()
    return out


def find_module(repos, name, depth=4):
    for r in repos:
        base = Path(r)
        if base.name == name and (base / "pom.xml").is_file():
            return str(base)
        stack = [(base, 0)]
        while stack:
            d, lv = stack.pop()
            try:
                kids = [x for x in d.iterdir() if x.is_dir() and not x.name.startswith(".") and x.name not in ("node_modules", "target", "src")]
            except OSError:
                continue
            for k in kids:
                if k.name == name and (k / "pom.xml").is_file():
                    return str(k)
                if lv + 1 < depth:
                    stack.append((k, lv + 1))
    return ""


def spring_props(module_dir, profiles):
    """Wirksame Werte (vereinfacht): application.* dann application-<profil>.* in Profil-Reihenfolge; profiles/ vor src/main/resources."""
    vals = {}
    md = Path(module_dir)
    for prof in [None] + list(profiles):
        for d in (md / "src" / "main" / "resources", md / "profiles"):
            for ext, fn in ((".yml", flatten_yaml), (".yaml", flatten_yaml), (".properties", flatten_props)):
                f = d / ("application%s%s" % ("-" + prof if prof else "", ext))
                if f.is_file():
                    try:
                        vals.update(fn(f.read_text(encoding="utf-8", errors="replace")))
                    except OSError:
                        pass
    return vals


LOCAL_URL = re.compile(r"(localhost|127\.0\.0\.1)(:)(\d{2,5})")


# -- Ports vergeben
class Ports:
    def __init__(self, slot):
        self.lo, self.hi = ports_of(slot)
        self.next = self.lo
        self.map = {}             # ursprünglicher Port → neuer Port (erster gewinnt, für Adressen)
        self.named = []           # [(name, port, ursprünglich)]

    def take(self, name, orig=None):
        if self.next > self.hi:
            raise ValueError("Der Port-Block des Universums ist voll (%d Ports)." % BLOCK)
        p = self.next
        self.next += 1
        self.named.append((name, p, orig))
        if orig and int(orig) not in self.map:
            self.map[int(orig)] = p
        return p

    def rewrite(self, text):
        """`localhost:<alt>` und `127.0.0.1:<alt>` auf die Ports dieses Universums."""
        return LOCAL_URL.sub(lambda m: "%s:%d" % (m.group(1), self.map.get(int(m.group(3)), int(m.group(3)))), text or "")


# -- Compose: gerendert hereinreichen, hier nur umbauen
def build_compose(rendered, services, ports, swap=None):
    """rendered: Ausgabe von `docker compose config --format json` (dict). Nur die gewählten Dienste und was sie brauchen,
    ohne container_name, veröffentlichte Ports aus dem Block. swap: {alter Repo-Pfad: Worktree} für build-Kontexte."""
    allsvc = rendered.get("services") or {}
    want, todo = set(), [s for s in services if s in allsvc]
    while todo:
        s = todo.pop()
        if s in want:
            continue
        want.add(s)
        dep = allsvc[s].get("depends_on") or {}
        todo.extend(d for d in (dep if isinstance(dep, (list, dict)) else []) if d in allsvc)
    out = {"services": {}}
    for s in sorted(want):
        svc = json.loads(json.dumps(allsvc[s]))
        svc.pop("container_name", None)
        new_ports = []
        for p in svc.get("ports") or []:
            if isinstance(p, dict):
                tgt, pub = p.get("target"), p.get("published")
                np_ = ports.take("%s:%s" % (s, tgt), int(pub) if str(pub or "").isdigit() else int(tgt))
                new_ports.append({"target": tgt, "published": str(np_), "protocol": p.get("protocol", "tcp"), "host_ip": "127.0.0.1"})
            else:
                parts = str(p).split(":")
                tgt = parts[-1].split("/")[0]
                pub = parts[-2] if len(parts) >= 2 else tgt
                np_ = ports.take("%s:%s" % (s, tgt), int(pub) if pub.isdigit() else int(tgt) if tgt.isdigit() else None)
                new_ports.append("127.0.0.1:%d:%s" % (np_, parts[-1]))
        if new_ports:
            svc["ports"] = new_ports
        b = svc.get("build")
        if isinstance(b, dict) and swap and b.get("context"):
            for old, new in swap.items():
                if b["context"] == old or b["context"].startswith(old.rstrip("/") + "/"):
                    b["context"] = new + b["context"][len(old.rstrip("/")):]
        out["services"][s] = svc
    for k in ("volumes", "networks"):
        if rendered.get(k):
            out[k] = {n: ({kk: vv for kk, vv in (v or {}).items() if kk != "name"} if isinstance(v, dict) else v) for n, v in rendered[k].items()}
    return out


# -- Konfigurationsordner (z. B. Apache James): Ports im Universum
BIND_PATTERNS = [re.compile(r"(<bind>[^<]*?:)(\d{2,5})(</bind>)"), re.compile(r"(<port>)(\d{2,5})(</port>)"),
                 re.compile(r"(^\s*port\s*=\s*)(\d{2,5})(\s*$)", re.M)]


def rewrite_conf(text, ports, label):
    """Eigene Ports (bind, port=) bekommen neue aus dem Block; Adressen auf lokale Dienste die des Universums."""
    def rep(m):
        p = ports.map.get(int(m.group(2))) or ports.take("%s:%s" % (label, m.group(2)), int(m.group(2)))
        return "%s%d%s" % (m.group(1), p, m.group(3))
    for pat in BIND_PATTERNS:
        text = pat.sub(rep, text)
    return ports.rewrite(text)


# -- Pfade aus dem Vorbild ins Universum
def path_rewriter(tpl, udir, swap, inplace=False):
    """`$PROJECT_DIR$/../<repo>` des Vorbilds zeigt im Universum auf denselben Ordner (oder auf den Worktree, wenn eingetauscht);
    `$PROJECT_DIR$/<etwas>` auf das Vorbild selbst, ausser das Universum ist ein Worktree des Vorbilds (inplace): dann liegt es schon da."""
    tpl, udir = Path(tpl), Path(udir)

    def rel(target):
        return os.path.relpath(str(target), str(udir)).replace(os.sep, "/")

    def one(m):
        repo, rest = m.group(1), m.group(2) or ""
        target = swap.get(repo) or str(tpl.parent / repo)
        return "$PROJECT_DIR$/" + rel(target) + rest

    def fn(text):
        text = re.sub(r"\$PROJECT_DIR\$/\.\./([^/\"'\s,;:<>]+)((?:/[^\"'\s,;:<>]*)?)", one, text)
        if inplace:
            return text
        text = re.sub(r"\$PROJECT_DIR\$/(?!\.\./)(?=[^\"'\s,;:<>])", lambda m: "$PROJECT_DIR$/" + rel(tpl) + "/", text)
        return text
    return fn


def remap(path, tpl, swap):
    """Datei eines Repos (deines Checkouts) auf denselben Pfad im eingetauschten Worktree, wenn es sie dort gibt."""
    base = Path(tpl).parent
    for repo, wt in (swap or {}).items():
        root = str(base / repo)
        if str(path) == root or str(path).startswith(root + os.sep):
            cand = Path(wt) / os.path.relpath(str(path), root)
            if cand.exists():
                return str(cand)
    return str(path)


# -- 0.49.1: Branches je Repo vorwählen (Einstellung «universes.branch_pattern», Standard `*{key}*`)
DEFAULT_PATTERN = "*{key}*"


def patterns(setting, key):
    """Muster aus der Einstellung (Komma oder Zeile getrennt), `{key}` durch den Ticket-Key ersetzt. Ohne Key keine Vorwahl."""
    out = []
    for p in re.split(r"[,\n]", setting or DEFAULT_PATTERN):
        p = p.strip()
        if not p or ("{key}" in p and not key):
            continue
        out.append(p.replace("{key}", key).lower())
    return out


def match_branches(branches, key, setting):
    """branches: [{name, local, remote, date}] (name ohne `origin/`). Markiert, was zum Muster passt, und gibt die beste Wahl zurück:
    passt, lokal vor nur entfernt, dann der neueste Commit."""
    import fnmatch
    pats = patterns(setting, key)
    for b in branches:
        b["match"] = bool(pats) and any(fnmatch.fnmatchcase(b["name"].lower(), p) for p in pats)
    hits = sorted([b for b in branches if b["match"]], key=lambda b: (not b.get("local"), -(b.get("date") or 0)))
    branches.sort(key=lambda b: (not b["match"], -(b.get("date") or 0)))
    return hits[0]["name"] if hits else ""


def default_picks(repos, key, setting, variant=None, src_repo="", src_kind=""):
    """Vorwahl je Repo für den Dialog. repos: [{name, exists, branches}] (branches wie bei match_branches).
    Standard (2026.50.2): nichts laden, d. h. Modul fällt weg und Maven nimmt das Release. Eine Vorlage mit `load` lädt diese Repos
    (passender Branch, sonst dein Checkout); alte Vorlagen ohne `load` laden alles ausser `drop`. Die Quelle (MR, Lauf) ist immer geladen.
    Setzt je Repo `pick` und `suggest` (passender Branch oder leer) und gibt nichts zurück."""
    v = variant or {}
    load = set(v["load"]) if "load" in v else (None if v else set())
    for r in repos:
        best = match_branches(r.get("branches") or [], key, setting) if r.get("exists") else ""
        r["suggest"] = best
        if src_repo and r["name"] == src_repo:
            r["pick"] = {"kind": src_kind}
        elif load is None:
            r["pick"] = {"kind": "release"} if r["name"] in (v.get("drop") or []) else ({"kind": "branch", "ref": best} if best else {"kind": "checkout"})
        elif r["name"] in load and r.get("exists"):
            r["pick"] = {"kind": "branch", "ref": best} if best else {"kind": "checkout"}
        else:
            r["pick"] = {"kind": "release"}


def rewrite_pom(text, tpl, udir, swap, drop, inplace=False):
    tpl, udir = Path(tpl), Path(udir)

    def where(target):              # inplace: was im Vorbild selbst liegt, liegt auch im Worktree
        t = Path(target)
        if inplace and (t == tpl or str(t).startswith(str(tpl) + os.sep)):
            return str(udir / os.path.relpath(str(t), str(tpl)))
        return str(t)

    def mod(m):
        target = (tpl / m.group(2)).resolve()
        name = target.name
        if name in drop:
            return ""
        t = swap.get(name) or where(target)
        return "%s%s%s" % (m.group(1), os.path.relpath(t, str(udir)).replace(os.sep, "/"), m.group(3))
    text = re.sub(r"(\s*<module>\s*)([^<]+?)(\s*</module>)", mod, text)
    text = re.sub(r"(<relativePath>\s*)([^<]+?)(\s*</relativePath>)",
                  lambda m: "%s%s%s" % (m.group(1), os.path.relpath(where((tpl / m.group(2)).resolve()), str(udir)).replace(os.sep, "/"), m.group(3)), text)
    return text


def _set_opt(cfg, name, value):
    for o in cfg.findall("option"):
        if o.get("name") == name:
            o.set("value", value)
            return
    ET.SubElement(cfg, "option", {"name": name, "value": value})


def _set_env(cfg, name, value):
    envs = cfg.find("envs")
    if envs is None:
        envs = ET.SubElement(cfg, "envs")
    for e in envs.findall("env"):
        if e.get("name") == name:
            e.set("value", value)
            return
    ET.SubElement(envs, "env", {"name": name, "value": value})


def _before(cfg, run_name, run_type):
    meth = cfg.find("method")
    if meth is None:
        meth = ET.SubElement(cfg, "method", {"v": "2"})
    meth.insert(0, ET.Element("option", {"name": "RunConfigurationTask", "enabled": "true", "run_configuration_name": run_name,
                                         "run_configuration_type": run_type}))


def _shell(name, script, workdir="$PROJECT_DIR$"):
    c = ET.Element("configuration", {"default": "false", "name": name, "type": "ShConfigurationType"})
    for k, v in (("SCRIPT_TEXT", script), ("INDEPENDENT_SCRIPT_PATH", "true"), ("SCRIPT_PATH", ""), ("SCRIPT_OPTIONS", ""),
                 ("INDEPENDENT_SCRIPT_WORKING_DIRECTORY", "true"), ("SCRIPT_WORKING_DIRECTORY", workdir), ("INDEPENDENT_INTERPRETER_PATH", "true"),
                 ("INTERPRETER_PATH", "/bin/bash"), ("INTERPRETER_OPTIONS", ""), ("EXECUTE_IN_TERMINAL", "true"), ("EXECUTE_SCRIPT_FILE", "false")):
        ET.SubElement(c, "option", {"name": k, "value": v})
    ET.SubElement(c, "envs")
    ET.SubElement(c, "method", {"v": "2"})
    return c


def _xml(cfg):
    root = ET.Element("component", {"name": "ProjectRunConfigurationManager"})
    root.append(cfg)
    ET.indent(root, "  ")
    return ET.tostring(root, encoding="unicode") + "\n"


def cfg_file(name):
    return "tinyops_" + re.sub(r"[^A-Za-z0-9]+", "_", name).strip("_")[:60] + ".xml"


# -- Der Plan: alle Dateien eines Universums, ohne etwas zu schreiben
def plan(tpl, udir, name, title, slot, variant, swap=None, drop=(), render=None, env_extra=None, inplace=False):
    """tpl: Vorbild-Ordner; udir: Ziel; swap: {Repo-Name: Worktree-Pfad}; variant: {configs: [Namen], profiles: [zusätzliche],
    compose: [{file, services}]}; render(files) → dict wie `docker compose config --format json`.
    Gibt {files: {relpfad: text}, copies: [(quelle, ziel)], ports: [...], compose: bool, warnings: [...]} zurück."""
    swap = dict(swap or {})
    tpl, udir = Path(tpl), Path(udir)
    if not NAME_RE.match(name):
        raise ValueError("Name des Universums: Kleinbuchstaben, Ziffern und Bindestrich, 2 bis 41 Zeichen.")
    info = template_info(tpl)
    repos = [str((tpl / m).resolve()) for m in info["modules"]]
    repos_eff = [swap.get(Path(r).name, r) for r in repos]
    ports, files, copies, warn = Ports(slot), {}, [], []
    rw = path_rewriter(tpl, udir, swap, inplace)
    files["pom.xml"] = rewrite_pom((tpl / "pom.xml").read_text(encoding="utf-8"), tpl, udir, swap, set(drop), inplace)
    # .idea ohne Persönliches und Module; Pfade umgeschrieben
    idea = tpl / ".idea"
    if idea.is_dir():
        for p in sorted(idea.rglob("*")):
            rel = p.relative_to(idea)
            if rel.parts[0] in SKIP_IDEA or p.suffix == ".iml" or not p.is_file():
                continue
            try:
                txt = p.read_text(encoding="utf-8")
            except (UnicodeDecodeError, OSError):
                continue
            files[str(Path(".idea") / rel)] = rw(txt)
    files[".idea/.name"] = title + "\n"
    # Compose zuerst: deren Ports brauchen die Profile und Konfigurationen
    comp = [c for c in (variant.get("compose") or []) if c.get("services")]
    has_compose = False
    if comp:
        if not render:
            warn.append("Docker Compose ist hier nicht verfügbar; die Umsysteme fehlen im Universum.")
        else:
            rendered = {"services": {}, "volumes": {}, "networks": {}}
            for c in comp:                               # je Datei einzeln: relative Pfade gelten zum Ordner ihrer Datei
                one = render(remap(c["file"], tpl, swap)) or {}      # 0.49.1: aus dem gewählten Branch, wenn das Repo eingetauscht ist
                for k in rendered:
                    rendered[k].update(one.get(k) or {})
            svc = [s for c in comp for s in c["services"]]
            cj = build_compose(rendered, svc, ports, swap={str(tpl.parent / k): v for k, v in swap.items()})
            files["compose.yaml"] = json.dumps(cj, indent=2, ensure_ascii=False) + "\n"
            has_compose = True
    # Run-Configs der Variante
    chosen = set(variant.get("configs") or [])
    found, apps, spring_over = set(), [], {}
    up_name = "tinyops · Umsysteme hoch"
    for f in config_files(tpl):
        try:
            root = ET.fromstring(rw(f.read_text(encoding="utf-8")))      # Pfade zuerst, danach kommen eigene $PROJECT_DIR$-Angaben dazu
        except (ET.ParseError, OSError, UnicodeDecodeError):
            continue
        for c in list(root.iter("configuration")):
            nm = c.get("name") or ""
            if nm not in chosen:
                continue
            found.add(nm)
            typ = c.get("type") or ""
            if "SpringBoot" in typ:
                profs = [p for p in re.split(r"[,\s]+", _opt(c, "ACTIVE_PROFILES")) if p]
                extra = [p for p in (variant.get("profiles") or []) if p not in profs]
                _set_opt(c, "ACTIVE_PROFILES", ",".join(profs + extra + [PROFILE]))
                vm = _opt(c, "VM_PARAMETERS")
                loc = "optional:file:$PROJECT_DIR$/spring/"
                if "-Dspring.config.additional-location=" in vm:
                    vm = re.sub(r"(-Dspring\.config\.additional-location=)(\S+)", lambda m: m.group(1) + m.group(2).rstrip(",") + "," + loc, vm, count=1)
                else:
                    vm = (vm + " -Dspring.config.additional-location=" + loc).strip()
                _set_opt(c, "VM_PARAMETERS", vm)
                mod = c.find("module")
                mdir = find_module(repos_eff, mod.get("name")) if mod is not None else ""
                vals = spring_props(mdir, profs + extra) if mdir else {}
                orig = int(vals.get("server.port") or 8080) if str(vals.get("server.port") or "8080").isdigit() else 8080
                p = ports.take(nm, orig)
                _set_env(c, "SERVER_PORT", str(p))
                if str(vals.get("management.server.port") or "").isdigit():
                    _set_env(c, "MANAGEMENT_SERVER_PORT", str(ports.take(nm + " (management)", int(vals["management.server.port"]))))
                for k, v in vals.items():                # lokale Adressen in den Profilen: im Profil tinyops auf die Dienste des Universums
                    if LOCAL_URL.search(v or ""):
                        spring_over[k] = v
                apps.append((nm, typ, p))
            elif typ == "Application":
                vm = _opt(c, "VM_PARAMETERS")
                m = re.search(r"-Dworking\.directory=(\S+)", vm)
                if m:
                    wd = m.group(1).replace("$MODULE_DIR$", "")
                    mod = c.find("module")
                    mdir = find_module(repos_eff, mod.get("name")) if mod is not None else ""
                    src = Path(mdir) / wd.lstrip("/") if mdir and m.group(1).startswith("$MODULE_DIR$") else Path(wd)
                    conf = src / "conf"
                    if conf.is_dir():
                        dest = "wd/%s" % slug(nm, 30)
                        for p_ in sorted(conf.rglob("*")):
                            if p_.is_file():
                                r_ = p_.relative_to(conf)
                                try:
                                    txt = p_.read_text(encoding="utf-8")
                                    files[str(Path(dest) / "conf" / r_)] = rewrite_conf(txt, ports, nm)
                                except UnicodeDecodeError:
                                    copies.append((str(p_), str(Path(dest) / "conf" / r_)))
                        _set_opt(c, "VM_PARAMETERS", vm.replace(m.group(0), "-Dworking.directory=$PROJECT_DIR$/" + dest))
                    else:
                        warn.append("«%s»: Arbeitsordner %s ohne conf/, bleibt wie im Vorbild." % (nm, wd))
                apps.append((nm, typ, None))
            elif "npm" in typ:
                p = ports.take(nm, 4200)
                args = c.find("arguments")
                cur = args.get("value") if args is not None else ""
                extra = "-- --port %d" % p
                pkg = c.find("package-json")
                pj = os.path.normpath((pkg.get("value") or "").replace("$PROJECT_DIR$", str(udir))) if pkg is not None else ""
                prox = None
                if pj:
                    for cand in ("proxy.conf.json", "src/proxy.conf.json", "proxy.conf.js"):
                        f_ = Path(pj).parent / cand
                        if f_.is_file() and f_.suffix == ".json":
                            prox = f_
                            break
                if prox:
                    dest = "fe/%s/proxy.conf.json" % slug(nm, 30)
                    files[dest] = "__PROXY__%s" % prox          # erst am Ende, wenn alle Ports vergeben sind
                    extra += " --proxy-config $PROJECT_DIR$/" + dest
                if args is None:
                    args = ET.SubElement(c, "arguments")
                args.set("value", (cur + " " + extra).strip())
                apps.append((nm, typ, p))
            else:
                apps.append((nm, typ, None))
            if has_compose and "Compound" not in typ:
                _before(c, up_name, "ShConfigurationType")
            c.set("name", nm)
            files[".idea/runConfigurations/" + cfg_file(nm)] = _xml(c)
    for nm in sorted(chosen - found):
        warn.append("Run-Config «%s» gibt es im Vorbild nicht (mehr)." % nm)
    # Adressen nachziehen, jetzt, da alle Ports vergeben sind
    for k, v in list(files.items()):
        if v.startswith("__PROXY__"):
            files[k] = ports.rewrite(Path(v[len("__PROXY__"):]).read_text(encoding="utf-8"))
        elif k.startswith(".idea/runConfigurations/tinyops_"):
            files[k] = ports.rewrite(v)
    over = {k: ports.rewrite(v) for k, v in sorted(spring_over.items()) if ports.rewrite(v) != v}
    files["spring/application-%s.properties" % PROFILE] = ("# tinyops: Adressen dieses Universums. Wird zuletzt geladen, nur hier.\n"
                                                         + "".join("%s=%s\n" % (k, v) for k, v in over.items()))
    if has_compose:
        files[".idea/runConfigurations/tinyops_Umsysteme_hoch.xml"] = _xml(_shell(up_name, "docker compose -p %s -f $PROJECT_DIR$/compose.yaml up -d --wait" % project(name)))
        files[".idea/runConfigurations/tinyops_Umsysteme_runter.xml"] = _xml(_shell("tinyops · Umsysteme runter", "docker compose -p %s -f $PROJECT_DIR$/compose.yaml down -v" % project(name)))
    runnable = [a for a in apps if a[1] not in ("CompoundRunConfigurationType", "ShConfigurationType")]
    if len(runnable) > 1:
        comp_c = ET.Element("configuration", {"default": "false", "name": "tinyops · Universum starten", "type": "CompoundRunConfigurationType"})
        for nm, typ, _ in runnable:
            ET.SubElement(comp_c, "toRun", {"name": nm, "type": typ})
        ET.SubElement(comp_c, "method", {"v": "2"})
        files[".idea/runConfigurations/tinyops_Universum_starten.xml"] = _xml(comp_c)
    env = ["# tinyops-Universum %s (%s)" % (name, title), "TINYOPS_UNIVERSE=%s" % name]
    for nm, p, orig in ports.named:
        env.append("%s=%d%s" % (re.sub(r"[^A-Z0-9]+", "_", nm.upper()).strip("_")[:50] + "_PORT", p, "   # vorher %s" % orig if orig else ""))
    for k, v in (env_extra or {}).items():
        env.append("%s=%s" % (k, v))
    files["universe.env"] = "\n".join(env) + "\n"
    meta = {"name": name, "title": title, "template": str(tpl), "slot": slot, "ports": [{"name": n, "port": p, "orig": o} for n, p, o in ports.named],
            "swap": swap, "drop": sorted(drop), "compose": has_compose, "variant": variant}
    files[MARK] = json.dumps(meta, indent=2, ensure_ascii=False) + "\n"
    # inplace: die Run-Configs des Vorbilds liegen im Worktree; nur die gewählten (umgeschrieben, oben) bleiben
    remove = sorted(r for r in (str(f.relative_to(tpl)) for f in config_files(tpl)) if r not in files) if inplace else []
    return {"files": files, "copies": copies, "ports": meta["ports"], "compose": has_compose, "warnings": warn, "meta": meta, "remove": remove}


def write(p, udir, inplace=False):
    udir = Path(udir)
    if udir.exists() and not (udir / MARK).is_file() and not (inplace and (udir / ".git").is_file()):
        raise ValueError("%s gibt es schon und ist kein Universum von tinyops." % udir)
    for rel in p.get("remove") or []:
        f = udir / rel
        if f.is_file() and "/.tinyops-wt/" in str(udir).replace("\\", "/") + "/":
            f.unlink()
    for rel, text in p["files"].items():
        f = udir / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text, encoding="utf-8")
    for src, rel in p["copies"]:
        f = udir / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, f)


def remove(udir):
    """Nur Ordner mit der Markierung, nur unter .tinyops-wt."""
    u = Path(udir)
    if "/.tinyops-wt/" not in str(u).replace("\\", "/") + "/" or not (u / MARK).is_file():
        raise ValueError("%s ist kein Universum von tinyops; nichts gelöscht." % u)
    shutil.rmtree(u)
