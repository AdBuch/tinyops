"""Bauplan eines Projekts (2026.53.8, Wunsch vom 30.12.): Maven → Docker-Images → Harbor und Kubernetes, oder ohne Pushen mit Compose.

Fachbereich Agentenläufe, nur Regeln, ohne App. Der Plan ist JSON und kommt aus der Analyse eines Agenten (prompts/build-analysis.md),
gilt also als fremde Eingabe: Er enthält nur Namen, Pfade und Werte, nie Befehle. Jedes Feld wird geprüft und gequotet, die Befehle
schreibt tinyops hier selbst. `commands` liefert sie für testspot.script.

* Tag: `<Ticket>-SNAPSHOT`. Der Tag wandert mit jedem Bau. Damit im Cluster sicher das eben Gebaute läuft, gibt `{pin:<image>}` Tag und
  Digest weiter; steht nur `{tag}` da, startet tinyops die Pods beim erneuten Ausrollen neu.
* Repos daneben (`../dlp-environment`): als eigener Worktree neben dem Haupt-Checkout, auf dem Branch des Tickets, wenn es einen gibt, sonst
  auf dem Standard-Branch. Dein Checkout bleibt, wie er ist. Abhängigkeiten mit einem Branch des Tickets baut Maven zuerst, in ein
  Repository nur für diesen Stand; `~/.m2` wird gelesen, nie beschrieben.
* `files` je Image: was die CI vor dem Docker-Bau in den Kontext legt (umbenannt, ausgepackt). tinyops baut dafür aus einer Kopie des
  Kontexts, der Worktree bleibt sauber.
* Vor dem Ausrollen rendert Helm alles einmal. Schreibt ein Chart fest in einen anderen Namespace, bricht der Lauf ab, bevor etwas startet.
* Compose: ein Zusatz setzt die Images ein, nimmt feste Containernamen weg und legt nur die genannten Ports auf 127.0.0.1."""
import json
import re
import shlex

import reviewenv
from common import UserError

SCHEMA = "tinyops-build/1"
TARGETS = {"cluster": "Harbor und Kubernetes", "compose": "Compose, ohne Pushen"}
TAG = "{ticket}-SNAPSHOT"
MAX_PORTS = 10
_NAME = re.compile(r"^[a-z0-9]([a-z0-9-]{0,38}[a-z0-9])?$")
_SERVICE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,62}$")
_PATH = re.compile(r"^(\.|(\.\./)?[A-Za-z0-9_@][A-Za-z0-9_.@+-]*(/[A-Za-z0-9_@.][A-Za-z0-9_.@+-]*)*)$")
_GLOB = re.compile(r"^[A-Za-z0-9_@*][A-Za-z0-9_.@+*-]*(/[A-Za-z0-9_@.*][A-Za-z0-9_.@+*-]*)*$")
_IMAGE = re.compile(r"^[a-z0-9]+([._-][a-z0-9]+)*(:[0-9]{1,5})?(/[a-z0-9]+(([._]|__|-+)[a-z0-9]+)*)+$")
_ARG = re.compile(r"^-[A-Za-z0-9][A-Za-z0-9_.:=,/@+!-]{0,200}$")
_GOAL = re.compile(r"^[a-z][A-Za-z0-9_.:-]{0,120}$")
_KEY = re.compile(r"^[A-Za-z_][A-Za-z0-9_.\[\]/-]{0,200}$")
_OCI = re.compile(r"^oci://[a-z0-9.-]+(:[0-9]{1,5})?(/[A-Za-z0-9._-]+)+$")
_VERSION = re.compile(r"^[A-Za-z0-9][A-Za-z0-9.+_-]{0,80}$")
_TAG = re.compile(r"^[A-Za-z0-9_.-]*\{ticket\}[A-Za-z0-9_.-]*$")
_SECRET = re.compile(r"(passw(or)?d|passwort|token|secret|api[_-]?key|credential)s?$", re.I)
_VAR = re.compile(r"\{(name|namespace|ticket|tag|build|(?:repo|pin):[a-z0-9-]+)\}")
_URLVAR = re.compile(r"\{(name|namespace|ticket|port:[A-Za-z0-9_.-]+)\}")


class _Bad(Exception):
    pass


def _dict(v, at):
    if not isinstance(v, dict):
        raise _Bad("%s: ein Objekt erwartet" % at)
    return v


def _list(v, at, most=40):
    if v is None:
        return []
    if not isinstance(v, list) or len(v) > most:
        raise _Bad("%s: eine Liste mit höchstens %d Einträgen erwartet" % (at, most))
    return v


def _str(v, at, rx, hint, empty=False):
    v = "" if v is None else v
    if not isinstance(v, str):
        raise _Bad("%s: Text erwartet" % at)
    v = v.strip()
    if not v and empty:
        return ""
    if not rx.fullmatch(v) or "/../" in v or v.endswith("/.."):
        raise _Bad("%s: %s («%s»)" % (at, hint, v[:60]))
    return v


def _path(v, at, empty=False):
    return _str(v, at, _PATH, "Pfad im Repo, oder ../<Repo>/… für ein Repo daneben", empty)


def _values(v, at, rx=_KEY):
    """Schlüssel und Werte; Text, Zahl oder ja/nein. Zugangsdaten gehören nicht hierher."""
    out = {}
    for k, x in _dict(v or {}, at).items():
        k = _str(k, at, rx, "Schlüssel nicht erlaubt")
        if isinstance(x, (dict, list)) or x is None:
            raise _Bad("%s.%s: Text, Zahl oder true/false erwartet" % (at, k))
        if isinstance(x, str):
            if len(x) > 400 or any(ord(c) < 32 for c in x):
                raise _Bad("%s.%s: eine Zeile, höchstens 400 Zeichen" % (at, k))
            if x and _SECRET.search(re.split(r"[.\[\]/]", k.rstrip("]"))[-1]):
                raise _Bad("%s.%s: sieht nach Zugangsdaten aus. Die gehören in ein Secret im Namespace, nicht in den Plan" % (at, k))
        out[k] = x
    return out


def _files(v, at):
    """Dateien für den Kontext: {from, to, not, extract, replace: [{in, find, with}]}."""
    out, line = [], re.compile(r"^[^\x00-\x1f]{1,300}$")
    for i, x in enumerate(_list(v, at, 20)):
        a = "%s[%d]" % (at, i)
        x = _dict(x, a)
        f = {"from": _str(x.get("from"), a + ".from", _GLOB, "Pfad im Projekt, * erlaubt"), "to": _path(x.get("to") or ".", a + ".to"),
             "not": [_str(n, a + ".not", _GLOB, "Dateiname, * erlaubt") for n in _list(x.get("not"), a + ".not", 10)],
             "extract": [_str(n, a + ".extract", _GLOB, "Muster im Archiv, * erlaubt") for n in _list(x.get("extract"), a + ".extract", 20)], "replace": []}
        if f["to"].startswith("../") or (f["to"] == "." and not f["extract"]):
            raise _Bad(a + ".to: Dateiname im Kontext des Images")
        for n, r in enumerate(_list(x.get("replace"), a + ".replace", 10)):
            b = "%s.replace[%d]" % (a, n)
            r = _dict(r, b)
            if any(not isinstance(r.get(k), str) for k in ("find", "with")) or not line.fullmatch(r["find"]) or (r["with"] and not line.fullmatch(r["with"])):
                raise _Bad(b + ": find und with als eine Zeile Text")
            f["replace"].append({"in": _str(r.get("in"), b + ".in", _GLOB, "Datei im Kontext, * erlaubt"), "find": r["find"], "with": r["with"]})
        out.append(f)
    return out


def _known(texts, images, at, rx):
    for t in texts:
        if not isinstance(t, str):
            continue
        rest = rx.sub("", t)
        if "{" in rest or "}" in rest:
            raise _Bad("%s: unbekannter Platzhalter in «%s»" % (at, t[:80]))
        for m in rx.finditer(t):
            kind, _, name = m.group(1).partition(":")
            if kind in ("repo", "pin") and name not in images:
                raise _Bad("%s: {%s} nennt kein Image dieses Projekts" % (at, m.group(1)))


def _clean(p, defaults):
    out = {"project": _str(p.get("project"), "project", _SERVICE, "Name des Repos")}
    at = out["project"]
    registry = str(defaults.get("registry") or "").strip().rstrip("/")
    tag = str(p.get("tag") or defaults.get("tag") or TAG).strip()
    out["tag"] = _str(tag, at + ".tag", _TAG, "Der Tag enthält {ticket}, sonst nur Buchstaben, Ziffern, Punkt und Bindestrich")
    if p.get("maven"):
        m, a = _dict(p["maven"], at + ".maven"), at + ".maven"
        goals = [_str(g, a + ".goals", _GOAL, "Ziel nicht erlaubt") for g in _list(m.get("goals"), a + ".goals", 8)] or ["package"]
        if any(re.search(r"deploy|release|(^|:)site", g) for g in goals):
            raise _Bad(a + ".goals: deploy und release veröffentlichen Artefakte. Zum Testen reicht package")
        args = [_str(x, a + ".args", _ARG, "Argument beginnt mit - und enthält keine Leer- oder Sonderzeichen") for x in _list(m.get("args"), a + ".args", 20)]
        args = [x for x in args if x not in ("-am", "--also-make")]          # setzt tinyops zusammen mit modules
        if any(re.match(r"-(pl|-projects|f|-file|s|-settings)([=./]|$)", x) for x in args):
            raise _Bad(a + ".args: Module gehören unter modules, das Verzeichnis unter dir")
        if any(re.match(r"-Dmaven\.repo\.local|-DaltDeploymentRepository", x) for x in args):
            raise _Bad(a + ".args: das lokale Repository setzt tinyops")
        for x in args:
            k, _, v = x.partition("=")
            if v and _SECRET.search(k):
                raise _Bad(a + ".args: Zugangsdaten gehören in die settings.xml auf dem Agenten-Rechner")
        out["maven"] = {"dir": _path(m.get("dir") or ".", a + ".dir"), "goals": goals, "args": args,
                        "modules": [_str(x, a + ".modules", re.compile(r"^:?[A-Za-z0-9_][A-Za-z0-9_./:-]{0,120}$"), "Modul wie bei -pl") for x in _list(m.get("modules"), a + ".modules")],
                        "java_home": _str(m.get("java_home"), a + ".java_home", re.compile(r"^/[A-Za-z0-9_./+-]{1,200}$"), "absoluter Pfad auf dem Agenten-Rechner", True)}
        if out["maven"]["dir"].startswith("../"):
            raise _Bad(a + ".dir: liegt im Projekt selbst; andere Repos gehören unter depends_on")
    out["depends_on"] = []
    for x in _list(p.get("depends_on"), at + ".depends_on"):
        x = _path(x, at + ".depends_on")
        if not re.fullmatch(r"\.\./[^/]+", x):
            raise _Bad(at + ".depends_on: Repos daneben als ../<Repo>")
        if x not in out["depends_on"]:
            out["depends_on"].append(x)
    imgs = []
    for i, x in enumerate(_list(p.get("images"), at + ".images", 12)):
        a = "%s.images[%d]" % (at, i)
        x = _dict(x, a)
        name = _str(x.get("name"), a + ".name", _NAME, "Kurzname, klein, mit Bindestrichen")
        image = str(x.get("image") or name).strip()
        if registry and "/" not in image:
            image = registry + "/" + image
        image = _str(image, a + ".image", _IMAGE, "Name ohne Tag mit Registry, z. B. harbor.example.ch/team/app")
        head = image.split("/")[0]
        if not ("." in head or ":" in head or head == "localhost"):
            raise _Bad(a + ".image: Die Registry fehlt, sonst ginge es an Docker Hub")
        if name in {n["name"] for n in imgs} or image in {n["image"] for n in imgs}:
            raise _Bad(a + ": Name oder Image doppelt")
        imgs.append({"name": name, "image": image, "dockerfile": _path(x.get("dockerfile") or "Dockerfile", a + ".dockerfile"), "context": _path(x.get("context") or ".", a + ".context"),
                     "args": _values(x.get("args"), a + ".args", re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,80}$")),
                     "platform": _str(x.get("platform"), a + ".platform", re.compile(r"^linux/[a-z0-9]+(/[a-z0-9]+)?$"), "z. B. linux/amd64", True), "files": _files(x.get("files"), a + ".files")})
        have = {f["to"] for f in imgs[-1]["files"]}
        for v in imgs[-1]["args"].values():
            if isinstance(v, str) and re.fullmatch(r"[^/]+\.(jar|war|zip|tgz|tar\.gz)", v) and v not in have:
                out.setdefault("hints", []).append("Image «%s»: %s erzeugt der Build unter anderem Namen oder Ort? Dann fehlt files, und der Docker-Bau findet die Datei nicht." % (name, v))
        if any(imgs[-1][k].startswith("../") for k in ("dockerfile", "context")):
            raise _Bad(a + ": Dockerfile und Kontext liegen im Projekt selbst")
    out["images"], names = imgs, {n["name"] for n in imgs}
    if p.get("k8s"):
        k, a = _dict(p["k8s"], at + ".k8s"), at + ".k8s"
        rel = []
        for i, x in enumerate(_list(k.get("releases"), a + ".releases", 8)):
            b = "%s.releases[%d]" % (a, i)
            x = _dict(x, b)
            chart = str(x.get("chart") or "")
            chart = _str(chart, b + ".chart", _OCI, "oci://<Registry>/<Chart>") if chart.startswith("oci:") else _path(chart, b + ".chart")
            r = {"name": _str(x.get("name"), b + ".name", re.compile(r"^[a-z0-9]([a-z0-9-]{0,18}[a-z0-9])?$"), "kurz, klein, höchstens 20 Zeichen"), "chart": chart,
                 "version": _str(x.get("version"), b + ".version", _VERSION, "Version des Charts", True),
                 "values": [_path(v, b + ".values") for v in _list(x.get("values"), b + ".values", 10)], "set": _values(x.get("set"), b + ".set")}
            _known(r["set"].values(), names, b + ".set", _VAR)
            said = " ".join(str(v) for v in r["set"].values())
            if "{repo:" in said and not re.search(r"\{(tag|build|pin:[a-z0-9-]+)\}", said):
                raise _Bad(b + ".set: Image ohne Tag, so liefe die Version aus dem Chart statt dieses Stands. Nimm {pin:<image>}, oder {build}, wenn sich mehrere Images einen Tag teilen")
            rel.append(r)
        if not rel or len({r["name"] for r in rel}) != len(rel):
            raise _Bad(a + ".releases: mindestens eines, jeder Name einmal")
        out["k8s"] = {"releases": rel, "url": _url(k.get("url"), a, ())}
        used = " ".join(str(v) for r in rel for v in r["set"].values())
        for n in names:
            if "{repo:%s}" % n not in used:
                out.setdefault("hints", []).append("Image «%s» kommt in keinem Release vor (set mit {repo:%s})." % (n, n))
    if p.get("compose"):
        c, a = _dict(p["compose"], at + ".compose"), at + ".compose"
        svc = {}
        for s, n in _dict(c.get("services") or {}, a + ".services").items():
            if n not in names:
                raise _Bad("%s.services.%s: «%s» ist kein Image dieses Projekts" % (a, str(s)[:40], str(n)[:40]))
            svc[_str(s, a + ".services", _SERVICE, "Dienst aus der Compose-Datei")] = n
        ports = {}
        for s, n in _dict(c.get("ports") or {}, a + ".ports").items():
            if isinstance(n, bool) or not isinstance(n, int) or not 0 < n < 65536:
                raise _Bad("%s.ports.%s: Port im Container als Zahl" % (a, str(s)[:40]))
            ports[_str(s, a + ".ports", _SERVICE, "Dienst aus der Compose-Datei")] = n
        files = [_path(f, a + ".files") for f in _list(c.get("files"), a + ".files", 6)]
        if not files or len(ports) > MAX_PORTS:
            raise _Bad(a + ": mindestens eine Compose-Datei und höchstens %d Ports" % MAX_PORTS)
        out["compose"] = {"files": files, "services": svc, "ports": ports, "start": [_str(s, a + ".start", _SERVICE, "Dienst") for s in _list(c.get("start"), a + ".start")],
                          "profiles": [_str(s, a + ".profiles", _SERVICE, "Profil") for s in _list(c.get("profiles"), a + ".profiles", 10)],
                          "wait": c.get("wait") is not False, "url": _url(c.get("url"), a, ports)}
    have = [t for t, k in (("cluster", "k8s"), ("compose", "compose")) if out.get(k)]
    if not have:
        raise _Bad(at + ": weder k8s noch compose. Eines davon braucht es, um den Stand zu starten")
    if "cluster" in have and not imgs:
        out.setdefault("hints", []).append("Kein Image: der Cluster bekommt nichts aus diesem Stand.")
    d = str(p.get("default") or "").strip()
    out["default"] = {"k8s": "cluster"}.get(d, d) if {"k8s": "cluster"}.get(d, d) in have else have[0]
    out["open"] = [" ".join(str(x).split())[:1200] for x in _list(p.get("open"), at + ".open", 60)][:20]
    return out


def _url(v, at, ports):
    v = str(v or "").strip()
    if not v:
        return ""
    _known([v], (), at + ".url", _URLVAR)
    if not re.fullmatch(r"https?://[^\s\"'<>`]{1,300}", v):
        raise _Bad(at + ".url: beginnt mit http:// oder https://")
    for m in _URLVAR.finditer(v):
        kind, _, name = m.group(1).partition(":")
        if kind == "port" and name not in ports:
            raise _Bad("%s.url: {%s} steht nicht unter ports" % (at, m.group(1)))
    return v


def clean(plan, defaults=None):
    """Plan eines Projekts prüfen: (Plan oder None, Fehler)."""
    try:
        return _clean(_dict(plan, "Plan"), defaults if isinstance(defaults, dict) else {}), ""
    except _Bad as e:
        return None, str(e)


def read_answer(text):
    """Antwort des Analyse-Agenten lesen (JSON, auch mit Text darum herum): {projects: [{project, plan, error}], open}."""
    text = str(text or "")
    if len(text) > 400000:
        raise UserError("Die Antwort ist zu lang (höchstens 400 000 Zeichen).")
    block = re.findall(r"```(?:json)?[ \t]*\r?\n(.*?)\r?\n[ \t]*```", text, re.S)
    raw = next((b for b in reversed(block) if '"projects"' in b), None) or text[text.find("{"):text.rfind("}") + 1]
    try:
        d = json.loads(raw)
    except ValueError as e:
        raise UserError("Kein gültiges JSON: %s. Füg die ganze Antwort des Agenten ein." % e)
    if not isinstance(d, dict) or d.get("schema") != SCHEMA or not isinstance(d.get("projects"), list):
        raise UserError("Erwartet wird {\"schema\": \"%s\", \"projects\": [...]}." % SCHEMA)
    out = []
    for p in d["projects"][:80]:
        plan, err = clean(p, d.get("defaults"))
        out.append({"project": str((p if isinstance(p, dict) else {}).get("project") or "?")[:80], "plan": plan, "error": err})
    if not out:
        raise UserError("Die Antwort nennt keine Projekte.")
    return {"projects": out, "open": [" ".join(str(x).split())[:1200] for x in (d.get("open") if isinstance(d.get("open"), list) else [])][:30]}


def summary(plan):
    """Was passiert, in Worten: eine Zeile je Schritt (Vorschau vor dem Übernehmen)."""
    m, out = plan.get("maven"), []
    if m:
        out.append("Maven: %s%s" % (" ".join(m["goals"] + m["args"]), " in " + m["dir"] if m["dir"] != "." else ""))
    if plan["depends_on"]:
        out.append("Zuerst, wenn dort ein Branch des Tickets liegt: %s" % ", ".join(d[3:] for d in plan["depends_on"]))
    out += ["Image %s:%s aus %s" % (i["image"], plan["tag"].replace("{ticket}", "<Ticket>"), i["dockerfile"]) for i in plan["images"]]
    if plan.get("k8s"):
        out.append("Kubernetes: pushen, dann Helm mit %s" % ", ".join("%s (%s)" % (r["name"], r["chart"]) for r in plan["k8s"]["releases"]))
    if plan.get("compose"):
        out.append("Compose, ohne Pushen: %s" % ", ".join(plan["compose"]["files"]))
    return out


# -- Befehle
def tag_of(plan, ticket):
    t = re.sub(r"[^A-Za-z0-9_.-]+", "-", str(ticket or "")).strip("-.")[:60] or "ohne-ticket"
    return plan["tag"].replace("{ticket}", t).lstrip("-.")[:128]


def release_of(ticket, root, name):
    """Name eines Releases, höchstens 53 Zeichen (Grenze von Helm)."""
    tail = "-%d-%s" % (int(root), name)
    return "ti-" + reviewenv.slug(ticket, 50 - len(tail)).strip("-") + tail


def port_of(root, i):
    return 14000 + int(root) % 390 * 10 + i


def _ticket_re(ticket):
    m = re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*-[0-9]+", str(ticket or "").strip())
    return "(^|[^A-Za-z0-9])%s([^0-9]|$)" % m.group(0) if m else ""


_HEAD = r'''fail() { echo "[tinyops] $1 fehlgeschlagen.${2:+ $2}${TE_OLD:+ Der bisherige Stand läuft weiter.}"; exit 1; }
say() { echo "[tinyops] $*"; }
# Ein Export hat ein eigenes Git; welches Repo dahinter steht, hat der Start vermerkt (tinyops.repo)
WT=$(pwd); O=$(git config --local tinyops.repo 2>/dev/null); [ -n "$O" ] || O="$(git rev-parse --git-common-dir 2>/dev/null)/.."
SIB=$(cd "$O/.." 2>/dev/null && pwd); mkdir -p "$TE_FILES.src"; OWN=
# Läufe desselben Tickets teilen sich auf einem Rechner den Tag. Vom Bauen bis zum Digest (Compose: bis zum Start) ist darum nur einer dran
hold() {
  B="${TE_FILES%/*}/$1.bau"; n=
  while ! mkdir "$B" 2>/dev/null; do
    p=$(cat "$B/pid" 2>/dev/null); [ -n "$p" ] || { sleep 1; p=$(cat "$B/pid" 2>/dev/null); }
    if { [ -z "$p" ] || ! kill -0 "$p" 2>/dev/null; } && mkdir "$B.alt" 2>/dev/null; then
      [ "$(cat "$B/pid" 2>/dev/null)" != "$p" ] || rm -rf "$B"; rmdir "$B.alt"; continue; fi
    [ -n "$n" ] || say "warte: ein anderer Lauf baut gerade dieselben Images"; n=1; sleep 1
  done
  echo $$ > "$B/pid"; trap 'rm -rf "$B"' EXIT
}
free() { rm -rf "$B"; trap - EXIT; }
# Repo daneben als eigener Worktree: Branch des Tickets, sonst Standard-Branch. Setzt D (Ordner) und T (gehört zum Ticket)
src() {
  o="$SIB/$1"; [ -n "$SIB" ] && git -C "$o" rev-parse HEAD >/dev/null 2>&1 || fail "Repo $1 finden" "Erwartet neben dem Projekt auf diesem Rechner: $o"
  GIT_TERMINAL_PROMPT=0 git -C "$o" fetch -q origin >/dev/null 2>&1 </dev/null || say "$1: fetch ging nicht, es gilt der letzte bekannte Stand"
  ref=; T=; [ -z "$TRE" ] || ref=$(git -C "$o" for-each-ref --sort=-committerdate --format='%(refname)' refs/heads refs/remotes/origin | grep -iE "$TRE" | head -n 1)
  if [ -n "$ref" ]; then T=1; elif [ "$2" = dep ]; then say "$1: kein Branch des Tickets, Maven nimmt das veröffentlichte Artefakt"; return; else for r in refs/remotes/origin/HEAD refs/remotes/origin/main refs/remotes/origin/master HEAD; do git -C "$o" rev-parse -q --verify "$r^{commit}" >/dev/null 2>&1 && { ref=$r; break; }; done; fi
  D="$TE_FILES.src/$1"; git -C "$o" worktree remove --force "$D" >/dev/null 2>&1; rm -rf "$D"
  git -C "$o" worktree add -q -f --detach "$D" "$ref" || fail "Repo $1 bereitstellen"
  say "$1: ${ref#refs/} ($(git -C "$D" log -1 --format='%h %s' | cut -c1-90))${T:+, Branch des Tickets}"
}
# Maven mit Wrapper, wenn es einen gibt. OWN: eigenes Repository für Abhängigkeiten dieses Tickets, ~/.m2 nur zum Lesen
mv_() {
  d=$1; shift; m=mvn; for w in "$d" "$(git -C "$d" rev-parse --show-toplevel 2>/dev/null)"; do [ -x "$w/mvnw" ] && { m="$w/mvnw"; break; }; done
  if [ -n "$OWN" ]; then
    (cd "$d" && "$m" -v 2>/dev/null) | grep -qE 'Apache Maven (3\.(9|[1-9][0-9])|[4-9])' || fail "Maven" "install und Abhängigkeiten dieses Tickets brauchen Maven 3.9 oder neuer, sonst landeten sie in ~/.m2."
    set -- "-Dmaven.repo.local=$TE_FILES.m2" "-Dmaven.repo.local.tail=$HOME/.m2/repository" -Dmaven.repo.local.tail.ignoreAvailability=true "$@"
  fi
  (cd "$d" && "$m" -B -ntp "$@")
}
# Maven-Platzhalter in allen Charts eines Ordners einsetzen: Version des Stands, sonst Eigenschaften aus dem POM ($2). Unbekanntes bleibt stehen
fill() {
  find "$1" \( -name Chart.yaml -o -name values.yaml \) ! -path '*/.git/*' | while read -r y; do for i in 1 2 3; do
    for k in $(grep -oE '[$][{][A-Za-z][A-Za-z0-9._-]*[}]' "$y" | tr -d '${}' | sort -u); do
      case "$k" in project.version|revision) v=$VER;; *.*) v=$(sed -n "s|.*<$k>\([^<]*\)</$k>.*|\1|p" "$2" 2>/dev/null | head -n 1);; *) v=;; esac
      [ -n "$v" ] || continue; v=$(printf '%s' "$v" | sed 's/[&|\\]/\\&/g')
      sed "s|[$]{$k}|$v|g" "$y" > "$y.neu" && mv "$y.neu" "$y"; done; done; done
}
lacks() { helm dependency list "$C" 2>/dev/null | awk '$NF == "missing" || /wrong version[ \t]*$/ {print $1}'; }
# Chart bereitmachen: Platzhalter und lokale Abhängigkeiten. Ein Chart aus dem Projekt selbst wird dafür kopiert. Setzt C
chart() {
  C=$1; [ -f "$C/Chart.yaml" ] || fail "Chart finden" "$C/Chart.yaml fehlt."
  top=$(git -C "$C" rev-parse --show-toplevel); own=1; case "$C" in "$TE_FILES.src"/*) own=;; esac
  if [ -n "$own" ] && { [ -n "$(lacks)" ] || find "$C" \( -name Chart.yaml -o -name values.yaml \) -exec grep -qE '[$][{](project[.]|revision|[a-z]+[.])' {} \; -print | grep -q .; }; then
    C="$TE_FILES.src/chart-$2"; rm -rf "$C"; cp -R "$1" "$C" || fail "Chart kopieren"; fill "$C" "$top/pom.xml"
  elif [ -z "$own" ]; then fill "$top" "$top/pom.xml"; fi
  bad=$(find "$C" -name Chart.yaml -exec grep -hoE '[$][{][^}]*[}]' {} \; | sort -u | tr '\n' ' ')
  [ -z "$bad" ] || fail "Chart vorbereiten" "Diese Platzhalter stehen nicht im POM neben den Charts: $bad"
  for n in $(lacks); do                         # Abhängigkeit aus demselben Repo: direkt daneben legen
    f=$(find "$top" -type d -name "$n" ! -path "$C/*" -exec test -f '{}/Chart.yaml' \; -print)
    [ -n "$f" ] && [ "$(echo "$f" | wc -l)" -eq 1 ] || continue; mkdir -p "$C/charts"; rm -rf "$C/charts/$n"; cp -R "$f" "$C/charts/$n"; [ -z "$own" ] || fill "$C/charts/$n" "$top/pom.xml"; done
  [ -z "$(lacks)" ] || helm dependency build "$C" || helm dependency update "$C" || fail "Abhängigkeiten des Charts" "Es fehlt: $(lacks | tr '\n' ' ')"
}
# Alles, was ausgerollt würde, einmal rendern: nichts davon darf fest in einen anderen Namespace ($1)
inside() {
  o=$(printf '%s\n' "$M" | awk -v want="$1" '/^[^ #-]/ {top=$1; ind=-1} /^kind:/ {k=$2}
    top == "metadata:" && /^ +[^ ]/ {match($0, /^ +/); if (ind < 0) ind=RLENGTH; if (RLENGTH == ind && $1 == "namespace:") {v=$2; gsub(/["\047]/, "", v); if (v != "" && v != want) print k " in " v}}' | sort -u | tr '\n' ' ')
  [ -z "$o" ] || fail "Namespace prüfen" "Das Chart schreibt fest ausserhalb von $1: $o. Dort startet tinyops nichts; das Chart braucht {{ .Release.Namespace }}."
}
# Datei aus dem Build suchen: genau eine. Setzt F
one() {
  F=; for f in "$@"; do [ -f "$f" ] || continue; [ -z "$F" ] || fail "Datei für das Image wählen" "Mehrere passen: ${F##*/}, ${f##*/}. Im Bauplan mit not eingrenzen."; F=$f; done
  [ -n "$F" ] || fail "Datei für das Image finden" "Nichts passt auf: $W"
}
'''


def _mix(text, vals):
    """Text mit Platzhaltern als ein Shell-Wort: Festes gequotet, {pin:…} als Variable aus dem Lauf."""
    out, pos = [], 0
    for m in _VAR.finditer(text):
        out.append(shlex.quote(text[pos:m.start()]) if m.start() > pos else "")
        out.append(vals[m.group(1)])
        pos = m.end()
    return "".join(out) + (shlex.quote(text[pos:]) if pos < len(text) else "") or "''"


def commands(plan, target, kube_tools, namespace, ticket, root, live):
    """{up, down, logs, url, images, tag} für ein Ziel. kube_tools: {helm, kubectl} mit Kontext und Namespace (testspot.tools); live: Zeile, die
    den ausgerollten Stand festhält, sobald Bauen und Pushen geklappt haben."""
    q = shlex.quote
    if target not in TARGETS or not plan.get("k8s" if target == "cluster" else "compose"):
        raise UserError("Dieses Projekt ist nicht für «%s» eingerichtet." % TARGETS.get(target, target))
    tag, tre = tag_of(plan, ticket), _ticket_re(ticket)
    refs = ["%s:%s" % (i["image"], tag) for i in plan["images"]]
    up = ["TRE=%s; VER=%s" % (q(tre), q("0.0.0-" + tag.replace("_", "-").replace(".", "-"))), _HEAD.rstrip("\n")]
    seen = {}

    def place(path, dep=False):
        """Pfad als Shell-Wort; ein Repo daneben wird beim ersten Mal bereitgestellt."""
        if not path.startswith("../"):
            return '"$WT"/' + q(path)
        repo, _, rest = path[3:].partition("/")
        if repo not in seen:
            seen[repo] = 1
            up.append("src %s%s" % (q(repo), " dep" if dep else ""))
        return '"$TE_FILES.src"/' + q(repo) + ("/" + q(rest) if rest else "")
    m = plan.get("maven")
    if m:
        if m["java_home"]:
            up.append("export JAVA_HOME=%s; PATH=\"$JAVA_HOME/bin:$PATH\"" % q(m["java_home"]))
        for d in plan["depends_on"] if tre else ():
            p = place(d, True)
            seen.pop(d[3:], None)              # dient dasselbe Repo später auch als Quelle, wird es dann ganz bereitgestellt
            up.append('if [ -n "$T" ]; then OWN=1; say %s; mv_ %s -DskipTests install || fail %s; fi' % (q("baue zuerst " + d[3:]), p, q("Maven in " + d[3:])))
        if any(re.search(r"(^|:)install", g) for g in m["goals"]):
            up.append("OWN=1")                       # install schreibt sonst den Stand des Tickets nach ~/.m2, wo ihn andere Builds finden
        up.append("say Maven; mv_ %s %s || fail Maven" % (place(m["dir"]), " ".join(q(x) for x in m["args"] + (["-pl", ",".join(m["modules"]), "-am"] if m["modules"] else []) + m["goals"])))
    if refs:
        up.append("hold %s" % q("%s-%s" % (plan["project"], tag)))
    for i, ref in zip(plan["images"], refs):
        opts = (["--platform", i["platform"]] if i["platform"] else []) + [x for k, v in i["args"].items() for x in ("--build-arg", "%s=%s" % (k, _word(v)))]
        pre, ctx = _context(i, place)
        up += pre
        up.append("say %s; echo %s >> \"$TE_FILES.images\"; docker build %s -f %s -t %s --label %s %s || fail %s" % (
            q("baue " + ref), q(ref), " ".join(q(x) for x in opts), place(i["dockerfile"]), q(ref), q("tinyops.ticket=%s" % ticket), ctx, q("Image %s bauen" % i["name"])))
    if target == "cluster":
        return dict(_cluster(plan, up, place, refs, kube_tools, namespace, ticket, root, live, tag), images=refs, tag=tag)
    return dict(_compose(plan, up, place, refs, ticket, root, live), images=refs, tag=tag)


def _glob(p):
    """Pfad mit * als Shell-Muster, alles andere gequotet."""
    return "*".join(shlex.quote(x) if x else "" for x in p.split("*"))


def _context(i, place):
    """Kontext mit den Dateien aus dem Build: Zeilen dafür und der Kontext als Shell-Wort."""
    q = shlex.quote
    if not i["files"]:
        return [], place(i["context"])
    out = ['X="$TE_FILES.ctx"; rm -rf "$X"; mkdir -p "$X" && cp -R %s/. "$X" || fail %s' % (place(i["context"]), q("Kontext von %s kopieren" % i["name"]))]
    for f in i["files"]:
        skip = '; '.join('for f; do shift; case "${f##*/}" in %s) ;; *) set -- "$@" "$f";; esac; done' % _glob(n) for n in f["not"])
        out.append('W=%s; set -- "$WT"/%s; %sone "$@"' % (q(f["from"]), _glob(f["from"]), skip + "; " if skip else ""))
        if f["extract"]:
            out.append('command -v unzip >/dev/null 2>&1 || fail "Archiv auspacken" "unzip fehlt auf diesem Rechner."; mkdir -p "$X"/%s && unzip -oq "$F" %s -d "$X"/%s || fail "Archiv auspacken" "$F"' % (
                q(f["to"]), " ".join(q(e) for e in f["extract"]), q(f["to"])))
        else:
            out.append('mkdir -p "$(dirname "$X"/%s)" && cp "$F" "$X"/%s || fail "Datei kopieren" "$F"' % (q(f["to"]), q(f["to"])))
        for r in f["replace"]:
            sed = "s|%s|%s|g" % (re.sub(r"([][\\.*^$|])", r"\\\1", r["find"]), re.sub(r"([\\&|])", r"\\\1", r["with"]))
            out.append('for f in "$X"/%s; do [ ! -f "$f" ] || { sed %s "$f" > "$f.neu" && mv "$f.neu" "$f"; } || fail "Text ersetzen" "$f"; done' % (_glob(r["in"]), q(sed)))
    return out, '"$X"'


def _word(v):
    return "true" if v is True else "false" if v is False else str(v)


def _cluster(plan, up, place, refs, t, namespace, ticket, root, live, tag):
    q, vals = shlex.quote, {"name": "", "namespace": shlex.quote(namespace), "ticket": shlex.quote(reviewenv.slug(ticket, 40)), "tag": shlex.quote(tag)}
    for n, (i, ref) in enumerate(zip(plan["images"], refs), 1):
        up.append('say %s; docker push %s || fail %s "Ist dieser Rechner bei der Registry angemeldet (docker login)?"' % (q("pushe " + ref), q(ref), q("Image %s pushen" % i["name"])))
        up.append("DIG=$(docker image inspect --format '{{range .RepoDigests}}{{println .}}{{end}}' %s | grep -F %s | head -n 1); [ -n \"$DIG\" ] || fail %s; PIN%d=%s\"@${DIG##*@}\"" % (
            q(ref), q(i["image"] + "@"), q("Digest von %s lesen" % i["name"]), n, q(tag)))
        vals["repo:" + i["name"]], vals["pin:" + i["name"]] = q(i["image"]), '"$PIN%d"' % n
    said = " ".join(str(x) for r in plan["k8s"]["releases"] for x in r["set"].values())
    if "{build}" in said:                            # ein eigener Tag je Bau, für Charts, in denen sich mehrere Images einen Tag teilen
        up.append("BLD=%s-$(date +%%y%%m%%d%%H%%M%%S)" % q(tag[:50]))
        vals["build"] = '"$BLD"'
        for i, ref in zip(plan["images"], refs):
            n = q(i["image"]) + ':"$BLD"'
            up.append('docker tag %s %s && echo %s >> "$TE_FILES.images" && docker push %s || fail %s' % (q(ref), n, n, n, q("Image %s mit eigenem Tag pushen" % i["name"])))
    up += ["free"] if refs else []
    check, steps, down, logs = [], [], [], []
    for n, r in enumerate(plan["k8s"]["releases"], 1):
        rel = release_of(ticket, root, r["name"])
        v = dict(vals, name=q(rel))
        if r["chart"].startswith("oci:"):
            c = q(r["chart"])
        else:
            check.append("chart %s %d; C%d=$C" % (place(r["chart"]), n, n))
            c = '"$C%d"' % n
        opt = ["--version " + q(r["version"])] if r["version"] else []
        opt += ["-f " + place(f) for f in r["values"]]
        for k, x in r["set"].items():
            text = isinstance(x, str)
            esc = _word(x).replace("\\", "\\\\").replace(",", "\\,")
            opt.append("%s %s=%s" % ("--set-string" if text else "--set", q(k), _mix(esc, v) if text else q(esc)))
        check.append('M=$(%s upgrade --install %s %s %s --dry-run) || fail %s; inside %s' % (t["helm"], rel, c, " ".join(opt), q("Chart von %s rendern" % rel), q(namespace)))
        steps.append("say %s; %s upgrade --install %s %s %s --wait --timeout 10m || { echo %s; exit 1; }" % (q("rolle %s aus" % rel), t["helm"], rel, c, " ".join(opt), q("[tinyops] Ausrollen von %s fehlgeschlagen." % rel)))
        if "{tag}" in " ".join(str(x) for x in r["set"].values()):       # Tag ohne Digest: ein neues Image unter demselben Tag braucht neue Pods
            steps.append('if [ -n "$TE_OLD" ]; then W=$(%s get deployment,statefulset -l app.kubernetes.io/instance=%s -o name) || { echo "[tinyops] Neustart der Pods fehlgeschlagen: Deployments nicht lesbar."; exit 1; }; for o in $W; do %s rollout restart "$o" && %s rollout status "$o" --timeout=5m || exit 1; done; fi' % (
                t["kubectl"], rel, t["kubectl"], t["kubectl"]))
        down.insert(0, "e=$(%s uninstall %s --wait 2>&1) || case \"$e\" in *'release: not found'*) ;; *) echo \"$e\"; exit 1;; esac; echo \"$e\"" % (t["helm"], rel))
        logs.append("%s logs -l app.kubernetes.io/instance=%s --all-containers --prefix --tail=200" % (t["kubectl"], rel))
    first = release_of(ticket, root, plan["k8s"]["releases"][0]["name"])
    url = _URLVAR.sub(lambda m: {"name": first, "namespace": namespace, "ticket": reviewenv.slug(ticket, 40)}.get(m.group(1), ""), plan["k8s"]["url"])
    # Repos daneben stehen schon in up (place); erst wenn alles rendert und im Namespace bleibt, wechselt der festgehaltene Stand
    return {"up": "\n".join(up + check + ["M="] + [live.rstrip("\n")] + steps), "down": "\n".join(down), "logs": "\n".join(logs), "url": url}


def _compose(plan, up, place, refs, ticket, root, live):
    q, c, name = shlex.quote, plan["compose"], release_of(ticket, root, "dc")
    by = {i["name"]: ref for i, ref in zip(plan["images"], refs)}
    files = " ".join("-f " + place(f) for f in c["files"])
    base = "docker compose -p %s %s%s" % (name, files, "".join(" --profile " + q(p) for p in c["profiles"]))
    ports = {s: port_of(root, i) for i, s in enumerate(c["ports"])}
    need = sorted(set(c["services"]) | set(c["ports"]) | set(c["start"]))
    img = "".join("%s) printf '    image: \"%%s\"\\n    build: !reset null\\n    pull_policy: never\\n' %s;; " % (q(s), q(by[n])) for s, n in c["services"].items())
    prt = "".join("%s) printf '    ports: !override\\n      - \"127.0.0.1:%d:%d\"\\n';; " % (q(s), ports[s], n) for s, n in c["ports"].items())
    up += ["SV=$(%s config --services) || fail 'Compose-Datei lesen'" % base,
           'for s in %s; do echo "$SV" | grep -qxF "$s" || fail "Dienst $s finden" "Er steht nicht in der Compose-Datei."; done' % " ".join(q(s) for s in need) if need else ":",
           "{ echo services:; for s in $SV; do printf '  %%s:\\n    container_name: !reset null\\n' \"$s\"; case \"$s\" in %s*) ;; esac; case \"$s\" in %s*) printf '    ports: !reset []\\n';; esac; done; } > \"$TE_FILES.compose.yml\"" % (img, prt),
           '%s -f "$TE_FILES.compose.yml" config -q || fail "Compose-Datei prüfen" "Es braucht Docker Compose 2.24 oder neuer."' % base, live.rstrip("\n"),
           '%s -f "$TE_FILES.compose.yml" up -d --remove-orphans%s %s || { echo "[tinyops] Starten mit Compose fehlgeschlagen."; exit 1; }' % (base, " --wait" if c["wait"] else "", " ".join(q(s) for s in c["start"]))]
    url = _URLVAR.sub(lambda m: {"name": name, "ticket": reviewenv.slug(ticket, 40)}.get(m.group(1)) or str(ports.get(m.group(1).partition(":")[2], "")), c["url"])
    return {"up": "\n".join(up), "down": "docker compose -p %s down -v --remove-orphans" % name, "logs": "docker compose -p %s logs --no-color --tail 200" % name, "url": url}
