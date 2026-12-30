"""Testen auf dem Agenten-Rechner (2026.53.8, Wunsch vom 29.12., E17). Fachbereich Agentenläufe, Regeln und Ablauf ohne App.

Je Rechner (jede SSH-Verbindung und dieser hier) stehen Kubernetes-Kontext und Namespace in den Einstellungen, je Projekt die Befehle,
mit denen ein Stand dort startet (Helm, Compose oder eigene). Daraus wird ein Skript je Lauf, `$R/<nr>.testenv`. Der Agent ruft es im
Lauf mit `tinyops-env test start|status|logs|stop` auf, du mit einem Klick. Beide benutzen dieselben Befehle, denselben Namen und
denselben Stand, also dieselbe Testumgebung. Eine Fortsetzung in derselben Sitzung behält sie (Schlüssel: erster Lauf der Sitzung).

Der Weg für Maven-Projekte ist der Bauplan (buildplan.py, 2026.53.8): Er kommt aus der Analyse eines Agenten und kennt zwei Ziele, Harbor mit
Kubernetes oder Compose ohne Pushen. Images dort heissen `<Ticket>-SNAPSHOT`.

Images (E37) bei eigenen Befehlen: Ist je Projekt ein Image-Name eingetragen, baut das Skript auf dem Agenten-Rechner aus dem Worktree und pusht es, bevor es
startet. Der Tag kommt immer von hier (`ti-<ticket>-<lauf>-<commit>`), nie `latest` und nie eine Version; ein Release lässt sich so nicht
überschreiben. Angemeldet ist jener Rechner selbst (`docker login`), tinyops kennt das Passwort nicht.

Grenzen: Es laufen nur Befehle aus deinen Einstellungen, mit den Rechten des Kontos auf jenem Rechner. tinyops gibt keine Zugangsdaten
mit und legt keine Namespaces an. Was im Namespace erlaubt ist, setzt der Cluster (RBAC); `check` zeigt es und warnt, wenn es mehr ist.

Shell, Läufe und Einstellungen werden hineingereicht (`Spot`)."""
import re
import shlex

import buildplan
import reviewenv
from common import UserError

FILES = {"cluster": "testcluster", "compose": "testcompose"}      # Bauplan: je Ziel ein Skript, $R/<nr>.testenv ist das Standard-Ziel
FILE = "testenv"                       # $R/<nr>.testenv
KEEP = "te[0-9]*.*"                    # Zustand und Stopp-Befehl: die Aufbewahrung der Logs löscht sie nie (Review vom 29.12.)
CONTEXT_RE = re.compile(r"^[A-Za-z0-9_.][A-Za-z0-9_.:@/+-]{0,199}$")
NS_RE = re.compile(r"^[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?$")
KINDS = {
    "plan": {"label": "Maven, Docker, Harbor (Bauplan)"},
    "helm": {"label": "Helm im Namespace", "image": "", "build": "docker build -t {image} .", "push": "docker push {image}",
             "up": "{helm} upgrade --install {name} ./helm --set image.repository={repo} --set image.tag={tag} --wait --timeout 10m", "down": "{helm} uninstall {name} --wait",
             "logs": "{kubectl} logs -l app.kubernetes.io/instance={name} --all-containers --prefix --tail=200", "url": ""},
    "compose": {"label": "Docker Compose", "up": "docker compose -p {name} up -d --build --wait", "down": "docker compose -p {name} down -v",
                "logs": "docker compose -p {name} logs --no-color --tail 200", "url": ""},
    "custom": {"label": "Eigene Befehle", "up": "", "down": "", "logs": "", "url": ""},
}
FIELDS = ("up", "down", "logs", "url")
IMAGE_FIELDS = ("image", "build", "push")
IMAGE_WORDS = ("image", "repo", "tag")
# Name ohne Tag. Zum Pushen gehört die Registry dazu: «team/app» ginge sonst ohne Hinweis an Docker Hub
IMAGE_RE = re.compile(r"^[a-z0-9]+([._-][a-z0-9]+)*(:[0-9]{1,5})?(/[a-z0-9]+(([._]|__|-+)[a-z0-9]+)*)*$")
KUBE_WORDS = ("helm", "kubectl", "context", "namespace")
WORDS = KUBE_WORDS + ("name", "port", "ticket", "sha", "branch") + IMAGE_WORDS
_WORD = re.compile(r"\{(%s)\}" % "|".join(WORDS))
MAX_SCRIPT = 36000                    # beide Skripte gehen mit dem Start als ein Argument über SSH (Grenze von Linux: 128 KB)
LIMIT = 2700                           # Sekunden je Befehl
STATES = ("startet", "läuft", "stoppt", "gestoppt", "fehler", "unklar")


# -- Einstellungen
def clean_kube(raw):
    """Kontext und Namespace eines Rechners: ({context, namespace} oder None, Fehler). Kontext leer: der aktuelle aus dessen kubeconfig."""
    raw = raw if isinstance(raw, dict) else {}
    ctx, ns = str(raw.get("context") or "").strip(), str(raw.get("namespace") or "").strip()
    if not ctx and not ns:
        return None, ""
    if ctx and not CONTEXT_RE.fullmatch(ctx):
        return None, "Kontext: Name wie in «kubectl config get-contexts», ohne Leerzeichen."
    if not ns:
        return None, "Zum Kontext gehört ein Namespace. tinyops arbeitet nur in diesem."
    if not NS_RE.fullmatch(ns):
        return None, "Namespace: Kleinbuchstaben, Ziffern und Bindestrich, höchstens 63 Zeichen."
    return {"context": ctx, "namespace": ns}, ""


def clean(item):
    """Befehle eines Projekts: (Eintrag oder None, Fehler)."""
    if not isinstance(item, dict) or not item.get("kind"):
        return None, ""
    if item["kind"] not in KINDS:
        return None, "Unbekannte Art «%s»." % str(item["kind"])[:20]
    if item["kind"] == "plan":
        plan, err = buildplan.clean(item.get("plan"))
        e = {"kind": "plan", "plan": plan}
        if plan and any(len(shlex.quote(script(e, {"context": "k" * 60, "namespace": "n" * 60}, "T" * 30 + "-1", 10 ** 6, target=t))) > MAX_SCRIPT for t in targets(e)):
            return None, "Der Bauplan ist zu gross für einen Lauf. Weniger Images oder Releases, oder Werte in eine Werte-Datei verschieben."
        return (e, "") if plan else (None, err)
    out = {"kind": item["kind"]}
    for k in FIELDS + IMAGE_FIELDS:
        v = str(item.get(k) or "").strip()
        if "\n" in v or "\r" in v or "\0" in v:
            return None, "Befehle bitte in einer Zeile (mehrere mit && verbinden)."
        if len(v) > 1000:
            return None, "Höchstens 1000 Zeichen je Befehl."
        out[k] = v
    if not out["up"] or not out["down"]:
        return None, "Zum Testen auf dem Agenten-Rechner braucht es Starten und Stoppen."
    if out["url"] and not re.match(r"^https?://", out["url"]):
        return None, "Die Adresse beginnt mit http:// oder https://."
    img = out["image"]
    if img and (len(img) > 180 or not IMAGE_RE.fullmatch(img)):
        return None, "Image: Name ohne Tag, klein geschrieben, z. B. registry.example.ch/team/app. Den Tag setzt tinyops."
    if not img and uses_image(*[out[k] for k in FIELDS + IMAGE_FIELDS]):
        return None, "Der Name des Images fehlt. Oder «Bauen» und «Pushen» leeren und {image}, {repo} und {tag} aus den Befehlen nehmen."
    for k, label in (("build", "Bauen"), ("push", "Pushen")):
        if out[k] and "{image}" not in out[k]:
            return None, "«%s» braucht {image}: so trägt das Image immer den Tag dieses Stands." % label
    if out["push"] and not has_registry(img):
        return None, "Zum Pushen gehört die Registry in den Namen, z. B. registry.example.ch/team/app (für Docker Hub: docker.io/team/app)."
    return out, ""


def uses_image(*texts):
    return any(m.group(1) in IMAGE_WORDS for t in texts for m in _WORD.finditer(t or ""))


def has_registry(image):
    head, slash, _ = str(image or "").partition("/")
    return bool(slash) and ("." in head or ":" in head or head == "localhost")


def tools(kube):
    """{helm} und {kubectl} mit festem Kontext und Namespace, damit kein Befehl aus Versehen woanders landet."""
    ctx, ns = kube.get("context") or "", shlex.quote(kube["namespace"])
    # Kontext leer: das Skript stellt beim Starten fest, welcher gerade gilt (TE_CTX), und bleibt bis zum Stoppen dabei
    flag = lambda name: "%s %s" % (name, shlex.quote(ctx)) if ctx else '${TE_CTX:+%s "$TE_CTX"}' % name
    return {"helm": "helm %s --namespace %s" % (flag("--kube-context"), ns), "kubectl": "kubectl %s --namespace %s" % (flag("--context"), ns),
            "context": shlex.quote(ctx) if ctx else '"$TE_CTX"', "namespace": ns}


def target_of(kube):
    """Namespace und Kontext als eine Zeile, zum Vergleichen und Anzeigen."""
    return " ".join(x for x in ((kube or {}).get("namespace"), (kube or {}).get("context")) if x)


def needs_kube(*texts):
    return any(m.group(1) in KUBE_WORDS for t in texts for m in _WORD.finditer(t or ""))


def fill(tmpl, vals):
    """Platzhalter einsetzen. {sha} und {branch} kennt erst das Skript (Stand beim Starten), alles andere ist schon gequotet."""
    return _WORD.sub(lambda m: vals.get(m.group(1), m.group(0)), tmpl or "")


# -- Name, Port, Skript
def key_of(root):
    return "te%d" % int(root)


def name_of(ticket, root):
    """Name in Helm, Compose und Kubernetes: ti-<ticket>-<lauf>, höchstens 50 Zeichen (Helm erlaubt 53)."""
    return ("ti-%s-%d" % (reviewenv.slug(ticket, 34), int(root)))[:50]


def port_of(root):
    return 18000 + int(root) % 2000


def targets(entry):
    """Ziele eines Bauplans, das Standard-Ziel zuerst; [] bei eigenen Befehlen."""
    p = (entry or {}).get("plan") or {}
    have = [t for t, k in (("cluster", "k8s"), ("compose", "compose")) if p.get(k)]
    return sorted(have, key=lambda t: t != p.get("default"))


def _plan_script(entry, kube, ticket, root, limit, target):
    q, kube = shlex.quote, kube or {}
    target = target or (targets(entry) or [""])[0]
    if target == "cluster" and not kube.get("namespace"):
        raise UserError(NO_NAMESPACE)
    c = buildplan.commands(entry["plan"], target, tools(kube) if target == "cluster" else {}, kube.get("namespace") or "", ticket, root, _LIVE)
    head = (("UP", c["up"]), ("LOGS", c["logs"]), ("REPO", ""), ("EACH", ""), ("DOCKER", "1" if c["images"] or target == "compose" else ""), ("TAG0", c["tag"] if c["images"] else ""))
    # DOWN steht einzeilig für den Vergleich in pre(); mehrzeilige Befehle verbindet darum ;
    return _HEADER + "# Ziel: %s\n" % target + "DOWN=%s\n" % q(" && ".join("{ %s; }" % x for x in c["down"].split("\n"))) + "".join("%s=%s\n" % (k, q(v)) for k, v in head) + _tail(
        target_of(kube) if target == "cluster" else "", c["url"], ticket, root, limit)


def _tail(target, url, ticket, root, limit):
    return "TARGET=%s\nURL=%s\nK=%s\nexport TE_NAME=%s TE_PORT=%d\n" % (
        shlex.quote(target), shlex.quote(url), key_of(root), shlex.quote(name_of(ticket, root)), port_of(root)) + _BODY.replace("@@LIMIT@@", str(limit))


_HEADER = "#!/bin/sh\n# Von tinyops: Testumgebung dieses Laufs. Befehle aus den Einstellungen des Projekts.\n"
NO_NAMESPACE = "Für diesen Rechner fehlt der Kubernetes-Namespace (Einstellungen → Coding-Agenten → Verbindungen)."


def script(entry, kube, ticket, root, limit=LIMIT, target=""):
    """Das Skript eines Laufs. Aufruf: sh <Datei> up|down|logs|status. Erwartet R (Ordner der Läufe) und den Arbeitsordner in TE_WD
    (oder das aktuelle Verzeichnis im Worktree). Exit 3: gerade ist ein anderer Befehl unterwegs."""
    if entry.get("kind") == "plan":
        return _plan_script(entry, kube, ticket, root, limit, target)
    q = shlex.quote
    if needs_kube(*[entry.get(k) for k in FIELDS]) and not (kube or {}).get("namespace"):
        raise UserError(NO_NAMESPACE)
    vals = dict(tools(kube) if (kube or {}).get("namespace") else {}, name=q(name_of(ticket, root)), port=str(port_of(root)), ticket=q(str(ticket or "")))
    run = dict(vals, sha='"$TE_SHA"', branch='"$TE_BRANCH"', image='"$TE_IMAGE"', tag='"$TE_TAG"', repo=q(entry.get("image") or ""))
    url = fill(entry.get("url"), {k: v.strip("'") for k, v in vals.items() if k not in ("helm", "kubectl")})
    todo = {k: fill(entry.get(k), run) for k in ("build", "push", "up", "down", "logs")}
    steps = ['echo "[tinyops] %s $TE_IMAGE"\n(\n%s\n) || { e=$?; echo "[tinyops] %s fehlgeschlagen.%s${TE_OLD:+ Der bisherige Stand läuft weiter.}"; exit $e; }\n' % (say, todo[k], word, hint)
             for k, say, word, hint in (("build", "baue", "Bauen", ""), ("push", "pushe", "Pushen", " Ist dieser Rechner bei der Registry angemeldet (docker login)?")) if todo[k]]
    cmds = "".join("%s=%s\n" % (k, q(v)) for k, v in (("UP", "".join(steps) + _LIVE + todo["up"]), ("DOWN", todo["down"]), ("LOGS", todo["logs"]),
                                                      ("REPO", entry.get("image") or ""), ("EACH", "1" if re.search(r"\$TE_(SHA|BRANCH|TAG|IMAGE)", todo["down"]) else ""), ("DOCKER", "1" if re.search(r"(^|[ ;&|(])docker ", todo["build"] + " ; " + todo["push"]) else "")))
    return _HEADER + cmds + "TAG0=\n" + _tail(target_of(kube) if needs_kube(*[entry.get(k) for k in FIELDS]) else "", url, ticket, root, limit)


# Erst wenn Bauen und Pushen geklappt haben, wechselt der festgehaltene Stand ($K.live); bis dahin gilt für Stoppen und Logs der bisherige
_LIVE = 'cp "$TE_STATE" "$TE_LIVE" || exit 1\n'
# Beim Starten legt das Skript sich selbst als $K.sh ab. Bis zum Stoppen gilt diese Fassung: Wer inzwischen Namespace oder Befehle ändert,
# stoppt trotzdem das, was wirklich läuft (Review vom 29.12.).
_BODY = r'''R="${TINYOPS_RUN_DIR:-$HOME/.tinyops/runs}"; S="$R/$K.state"; L="$R/$K.log"; X="$R/$K.lock"; A="$R/$K.sh"; V="$R/$K.live"; TE_FILES="$R/$K"; export TE_FILES
if [ "$0" != "$A" ] && [ -f "$A" ] && [ "${1:-status}" != up ] && [ "${1:-status}" != pre ]; then exec sh "$A" "$@"; fi
WD="${TE_WD:-}"; [ -n "$WD" ] || WD=$(git rev-parse --show-toplevel 2>/dev/null || pwd)
P=$("${SHELL:-/bin/sh}" -l -c 'printf "\n%s" "$PATH"' 2>/dev/null </dev/null | tail -n 1); [ -n "$P" ] && PATH="$P:$PATH"; export PATH
busy() { p=$(cat "$X/pid" 2>/dev/null); [ -n "$p" ] || { sleep 1; p=$(cat "$X/pid" 2>/dev/null); }; [ -n "$p" ] && kill -0 "$p" 2>/dev/null; }
put() { printf '%s\n%s\n%s\n%s\n%s\n%s\n%s\n%s\n' "$1" "$2" "$TE_SHA" "$TE_DIRTY" "$(date +%s)" "$TE_BRANCH" "$TE_CTX" "$TE_TAG" > "$S.tmp" && mv "$S.tmp" "$S"; }
# Stand vom Starten: {sha} und {branch} heissen beim Stoppen und in den Logs dasselbe wie damals
was() { if [ -f "$V" ]; then sed -n "$1p" "$V"; else sed -n "$1p" "$S" 2>/dev/null; fi; }
back() { TE_SHA=$(was 3); TE_DIRTY=$(was 4); TE_BRANCH=$(was 6); TE_CTX=$(was 7); TE_TAG=$(was 8); TE_IMAGE="${REPO:+$REPO:$TE_TAG}"; export TE_SHA TE_BRANCH TE_CTX TE_TAG TE_IMAGE; }
state() {
  s=$(head -n 1 "$S" 2>/dev/null)
  case "$s" in startet|stoppt) [ -d "$X" ] && busy || s=unklar;; esac
  echo "${s:-gestoppt}"
}
# Alle Prozesse eines Befehls beenden, auch Kindeskinder: 0, wenn keiner mehr lebt. Mit setsid hat er eine eigene Gruppe, sonst über ps.
kids() { ps -A -o pid=,ppid= 2>/dev/null | awk -v r="$1" '{p[$1]=$2} END {for (x in p) {y=x; n=0; while (y in p && y != r && n++ < 100) y=p[y]; if (y == r && x != r) print x}}'; }
stopall() {
  all="$1 $(kids "$1")"
  for g in TERM KILL; do
    [ -z "$G" ] || kill -$g -- "-$1" 2>/dev/null; kill -$g $all 2>/dev/null
    n=0; while [ "$n" -lt 5 ]; do left=; for a in $all; do case "$(ps -o stat= -p "$a" 2>/dev/null)" in ""|Z*) ;; *) left=1;; esac; done
      [ -z "$G" ] || [ -z "$(ps -A -o pgid=,stat= 2>/dev/null | awk -v g="$1" '$1 == g && $2 !~ /^Z/')" ] || left=1
      [ -n "$left" ] || return 0; sleep 1; n=$((n + 1)); done
  done
  return 1
}
# Nach dem Stoppen weg: lokal gebaute Images, bereitgestellte Repos daneben und das eigene Maven-Repository. In der Registry löscht tinyops nichts
images() {
  for w in "$TE_FILES.src"/*; do [ ! -e "$w/.git" ] || git -C "$w" worktree remove --force "$w" >/dev/null 2>&1; done
  rm -rf "$TE_FILES.src" "$TE_FILES.ctx" "$TE_FILES.m2" "$TE_FILES.compose.yml"
  [ -f "$R/$K.images" ] || return 0; sort -u "$R/$K.images" | while read -r i; do
    ! grep -lxF -- "$i" "$R"/te*.images 2>/dev/null | grep -qvxF "$R/$K.images" || continue       # ein anderer Lauf desselben Tickets führt es noch
    docker image rm "$i" >/dev/null 2>&1 </dev/null; done; rm -f "$R/$K.images"
}
nope() { echo "Gerade ist ein anderer Befehl für diese Testumgebung unterwegs." >&2; exit 3; }
# Die Sperre gilt ab hier bis zum Ende: Prüfen, Festhalten des Stopp-Befehls und Ausführen gehören zu genau einem Aufruf
lock() {
  if ! mkdir "$X" 2>/dev/null; then
    ! busy || nope
    mkdir "$X.alt" 2>/dev/null || nope           # verwaiste Sperre: nur einer räumt sie weg
    if [ -d "$X" ] && busy; then rmdir "$X.alt"; nope; fi
    rm -rf "$X"; mkdir "$X" 2>/dev/null || { rmdir "$X.alt"; nope; }
    echo $$ > "$X/pid"; rmdir "$X.alt"
  fi
  echo $$ > "$X/pid"; trap 'rm -rf "$X"' EXIT
}
go() {
  c=; G=$(command -v setsid 2>/dev/null)
  trap 'if stopall "$c"; then put fehler 130; else put unklar 130; fi; exit 130' INT TERM HUP
  if [ "$1" = startet ]; then
    [ -d "$WD" ] || { echo "Arbeitsordner fehlt: $WD" >&2; exit 4; }
    TE_SHA=$(git -C "$WD" rev-parse HEAD 2>/dev/null); TE_DIRTY=$(git -C "$WD" status --porcelain 2>/dev/null | wc -l | tr -d ' ')
    TE_BRANCH=$(git -C "$WD" rev-parse --abbrev-ref HEAD 2>/dev/null); TE_CTX=$CTX
    # Tag je Stand: Commit, bei nicht Committetem dazu die Zeit, damit nie zwei Inhalte denselben Tag tragen
    TE_TAG="$TE_NAME-$(printf '%.12s' "${TE_SHA:-0}")"; [ "${TE_DIRTY:-0}" = 0 ] && [ -n "$TE_SHA" ] || TE_TAG="$TE_TAG-$(date +%s)"
    [ -z "$TAG0" ] || TE_TAG=$TAG0
    TE_IMAGE="${REPO:+$REPO:$TE_TAG}"; [ -z "$REPO" ] || [ -z "$DOCKER" ] || echo "$TE_IMAGE" >> "$R/$K.images"
  else back; fi
  TE_STATE="$S"; TE_LIVE="$V"; TE_OLD=; [ ! -f "$V" ] || TE_OLD=1
  export TE_SHA TE_BRANCH TE_CTX TE_TAG TE_IMAGE TE_STATE TE_LIVE TE_OLD; put "$1" ""
  ( cd "$WD" 2>/dev/null || cd "$HOME"; exec $G sh -c "$3" ) > "$L" 2>&1 </dev/null & c=$!; gone=1
  t=0; while kill -0 "$c" 2>/dev/null; do [ "$t" -ge @@LIMIT@@ ] && { stopall "$c" || gone=; echo "[tinyops] nach @@LIMIT@@ s abgebrochen" >> "$L"; break; }; sleep 1; t=$((t + 1)); done
  if [ -n "$gone" ]; then wait "$c"; rc=$?; else echo "[tinyops] Prozesse des Befehls liessen sich nicht beenden." >> "$L"; put unklar 124; tail -n 40 "$L"; exit 124; fi
  if [ "$rc" = 0 ]; then put "$2" 0; [ "$2" != gestoppt ] || { rm -f "$A" "$V"; images; }; else put fehler "$rc"; fi
  tail -n 40 "$L"; [ "$rc" = 0 ] || echo "[tinyops] $1: Exit $rc" >&2
  [ "$rc" = 0 ] && [ "$2" = "läuft" ] && echo "[tinyops] Testumgebung $TE_NAME läuft${URL:+: $URL}"
  exit "$rc"
}
# Welcher Kontext gilt gerade, wenn keiner eingestellt ist? Leer bei einem ServiceAccount ohne kubeconfig, dann gibt es nur einen Cluster
CTX=; case "$TARGET" in ""|*" "*) ;; *) case "${1:-}" in up|pre) CTX=$(kubectl config current-context 2>/dev/null);; esac;; esac
# Darf jetzt gestartet werden? 3: Befehl unterwegs, 4: Ordner fehlt, 6: es läuft noch etwas mit anderem Ziel
pre() {
  if [ -d "$X" ] && busy && [ "$p" != $$ ]; then nope; fi
  [ -d "$WD" ] || { echo "Arbeitsordner fehlt: $WD" >&2; exit 4; }
  if [ -n "$DOCKER" ] && ! command -v docker >/dev/null 2>&1; then echo "Zum Bauen und Pushen fehlt docker auf diesem Rechner." >&2; exit 5; fi
  if [ -f "$A" ] && [ "$(grep -m1 '^DOWN=' "$A"; grep -m1 '^TARGET=' "$A")" != "$(grep -m1 '^DOWN=' "$0"; grep -m1 '^TARGET=' "$0")" ]; then
    echo "Namespace, Kontext oder Stopp-Befehl haben sich geändert, und die Testumgebung mit den alten Einstellungen steht noch. Zuerst stoppen, dann neu starten." >&2; exit 6; fi
  if [ -f "$A" ] && [ "$(was 7)" != "$CTX" ]; then
    echo "Auf diesem Rechner gilt inzwischen ein anderer Kubernetes-Kontext ($CTX); die Testumgebung steht noch in $(was 7). Zuerst stoppen, dann neu starten." >&2; exit 6; fi
  if [ -n "$EACH" ] && [ -f "$V" ] && { [ "$(grep -m1 '^REPO=' "$A" 2>/dev/null)" != "$(grep -m1 '^REPO=' "$0")" ] || [ "$(was 3)" != "$(git -C "$WD" rev-parse HEAD 2>/dev/null)" ] || [ "$(was 6)" != "$(git -C "$WD" rev-parse --abbrev-ref HEAD 2>/dev/null)" ] || [ "$(was 4)" != 0 ] || [ -n "$(git -C "$WD" status --porcelain 2>/dev/null)" ]; }; then
    echo "Der Stopp-Befehl dieses Projekts gilt nur für den Stand, der gerade läuft ({sha}, {branch}, {tag} oder {image}). Zuerst stoppen, dann den neuen Stand starten." >&2; exit 6; fi
}
case "${1:-status}" in
  pre) pre;;
  down) lock; [ -f "$V" ] || DOWN=true      # nie ausgerollt (z. B. Bau fehlgeschlagen): nichts zu stoppen
    go stoppt gestoppt "$DOWN";;
  up) lock; pre; cp "$0" "$A.tmp" && mv "$A.tmp" "$A" || exit 5; go startet läuft "$UP";;
  logs) [ -n "$LOGS" ] || { echo "Für Logs ist kein Befehl eingetragen." >&2; exit 2; }; cd "$WD" 2>/dev/null || cd "$HOME"; back; exec sh -c "$LOGS";;
  status) echo "Testumgebung $TE_NAME: $(state)"; h=$(was 3 | cut -c1-10); [ -z "$h" ] || echo "Stand: $h"; [ -z "$URL" ] || echo "Adresse: $URL"; echo "Port: $TE_PORT";;
  raw) echo "$TE_NAME"; echo "$TE_PORT"; echo "$URL"; echo "$TARGET"; state; sed -n 2p "$S" 2>/dev/null | grep . || echo; for i in 3 4 5 7 8; do echo "$(was $i)"; done; echo "@@LOG"; tail -n 60 "$L" 2>/dev/null; true;;
  *) echo "up, down, logs oder status" >&2; exit 2;;
esac
'''


def parse(out):
    """Ausgabe von «raw»: Name, Port, Adresse, Ziel (wie beim Starten), Zustand, Exit-Code, Commit, offene Änderungen, Zeit, Tag des Images, Ende der Ausgabe."""
    head, _, log = str(out or "").partition("@@LOG\n")
    rows = (head.split("\n") + [""] * 11)[:11]
    (name, port, url, target), rows = rows[:4], rows[4:]
    tag, ctx = rows.pop(), rows.pop()
    target += " " + ctx if ctx and " " not in target and target else ""        # Kontext war leer: der beim Starten festgestellte
    num = lambda s: int(s) if s.strip().isdigit() else 0
    return {"name": name[:60], "port": num(port), "url": url[:400] if re.match(r"^https?://", url) else "", "target": target[:300], "tag": tag[:128] if re.fullmatch(r"[\w][\w.-]*", tag) else "", "state": rows[0] if rows[0] in STATES else "gestoppt", "rc": rows[1] if rows[1].isdigit() else "", "sha": rows[2][:40] if re.fullmatch(r"[0-9a-f]{7,64}", rows[2]) else "",
            "dirty": num(rows[3]), "ts": num(rows[4]), "log": log[-8000:]}


# -- Ablauf für einen Lauf
def why_not(run, entry):
    """Warum ein Lauf keine Testumgebung auf seinem Rechner haben kann, sonst ''."""
    if not run:
        return "Diesen Lauf gibt es nicht (mehr)."
    if run.get("mode") == "api":
        return "Dieses Review hatte nur die Änderungen. Zum Testen braucht es «Ganzes Repository»."
    if run.get("mode") not in ("worktree", "export"):
        return "Dieser Lauf hat keinen eigenen Arbeitsordner."
    if not entry:
        return "Für dieses Projekt ist nicht eingetragen, wie es auf dem Agenten-Rechner startet (Einstellungen → Coding-Agenten → Testen)."
    return ""


class Spot:
    """Ports: run_of(id) -> Lauf oder None; chain(run) -> Läufe derselben Sitzung (ältester zuerst); entry_of(run), kube_of(run) ->
    Einstellungen; shell(run, script, timeout) -> (rc, stdout, stderr) auf dem Rechner des Agenten mit R und ID, UserError wenn nicht
    erreichbar; audit(action, target, **detail); scrub für Ausgaben; get(k), put(k, v): Speicher für den Schlüssel je Lauf."""

    def __init__(self, run_of, chain, entry_of, kube_of, shell, audit, scrub, get, put):
        self.run_of, self.chain, self.entry_of, self.kube_of, self.shell, self.audit, self.scrub, self.get, self.put = run_of, chain, entry_of, kube_of, shell, audit, scrub, get, put

    def _known(self, run):
        v = self.get("testenv.key.%d" % int(run["id"])) or ""
        return int(v) if v.isdigit() else None

    def _root(self, run):
        """Schlüssel der Testumgebung: der erste Lauf der Sitzung, beim Start festgehalten. Er bleibt, auch wenn frühere Läufe gelöscht werden."""
        k = self._known(run)
        if k is None:
            first = self.chain(run)[0]
            k = self._known(first) or first["id"]
            self.put("testenv.key.%d" % int(run["id"]), str(k))
        return k

    def text(self, run, target=""):
        """Skript für den Start eines Laufs oder '' (nicht eingerichtet)."""
        e = self.entry_of(run)
        return script(e, self.kube_of(run), run.get("ticket"), self._root(run), target=target or (self.usable(run) or [""])[0]) if e else ""

    def usable(self, run):
        """Ziele des Bauplans, die auf diesem Rechner gehen: ohne Namespace bleibt nur Compose."""
        have = targets(self.entry_of(run))
        return have if (self.kube_of(run) or {}).get("namespace") else [t for t in have if t != "cluster"]

    def files(self, run):
        """Dateien, die ein Lauf beim Start bekommt: {Name: Skript}. Ohne nutzbares Ziel keine."""
        out, e = {}, self.entry_of(run)
        for t in self.usable(run) or ([""] if e else []):
            try:
                body = self.text(run, t)
            except UserError:
                continue
            out[FILES[t] if FILE in out else FILE] = body        # das Standard-Ziel steht nur in FILE; tinyops-env erkennt es an «# Ziel:»
        return out

    def _ready(self, rid):
        run = self.run_of(rid)
        why = why_not(run, (self.entry_of(run) or (self.left(run) and {"alt": 1})) if run else None)      # läuft noch etwas, geht Stoppen auch ohne Eintrag
        if why:
            raise UserError(why)
        last = self.chain(run)[-1]
        return last if last.get("wt") else run

    def _call(self, run, what, timeout=25, detach=False, target=""):
        """Skript frisch hinschreiben (die Einstellungen können sich geändert haben) und aufrufen."""
        try:
            body = self.text(run, target)
        except UserError:                  # Namespace inzwischen weg: für alles ausser Starten gilt die Fassung vom Start
            if what in ("pre", "up"):
                raise
            body = ""
        wd = run.get("wt") or ""
        if not body:
            if what in ("pre", "up"):
                raise UserError(why_not(run, None))
            a = '"$R/%s.sh"' % key_of(self._root(run))
            sc = "[ -f %s ] || exit 7\nTINYOPS_RUN_DIR=\"$R\" TE_WD=%s %ssh %s %s" % (a, shlex.quote(wd), "nohup " if detach else "", a, what)
            return self.shell(run, sc + (" >/dev/null 2>&1 </dev/null & echo gestartet\n" if detach else "\n"), timeout)
        d = "TINYOPS_TE_EOF"
        f = '"$R/%d.%s"' % (int(run["id"]), FILES.get(target, FILE))
        call = "TINYOPS_RUN_DIR=\"$R\" TE_WD=%s %ssh %s %s" % (shlex.quote(wd), "nohup " if detach else "", f, what)
        return self.shell(run, "umask 077; cat > %s.tmp <<'%s'\n%s%s\nmv %s.tmp %s\n%s\n" % (
            f, d, body, d, f, f, call + " >/dev/null 2>&1 </dev/null & echo gestartet" if detach else call), timeout)

    def state(self, rid):
        run = self.run_of(rid)
        e = self.entry_of(run) if run else None
        why = why_not(run, e or (run and self.left(run) and {"alt": 1}))
        if why:
            return {"ok": False, "why": why}
        run = self._ready(rid)
        out = {"ok": True, "kind": KINDS[e["kind"]]["label"] if e else "Frühere Einstellung", "logs": bool(e.get("logs")) if e else True}
        if e and e["kind"] == "plan":
            out.update(targets=[{"id": t, "label": buildplan.TARGETS[t]} for t in self.usable(run)], images=[i["image"] for i in e["plan"]["images"]], logs=True)
        if e and (e.get("build") or e.get("push")):
            out.update(repo=e.get("image") or "", build=bool(e.get("build")), push=bool(e.get("push")))
        try:
            rc, txt, err = self._call(run, "raw")
        except UserError as x:
            return dict(out, ok=False, why=str(x))
        if rc == 7:                        # nichts läuft, und mit den heutigen Einstellungen liesse sich nichts starten: der Grund dafür
            try:
                self.text(run)
            except UserError as x:
                return dict(out, ok=False, why=str(x))
        if rc:
            return dict(out, ok=False, why=self.scrub(err or txt)[:300] or "Exit %s" % rc)
        st = parse(txt)
        st["log"] = self.scrub(st["log"])
        ns, _, ctx = st.pop("target").partition(" ")
        return dict(out, **st, **({"kube": {"namespace": ns, "context": ctx}} if ns else {}))

    def do(self, rid, action, target=""):
        run = self._ready(rid)
        if action not in ("up", "down", "logs"):
            raise UserError("Starten, stoppen oder Logs?")
        if target and target not in targets(self.entry_of(run)):
            raise UserError("Dieses Ziel ist für das Projekt nicht eingerichtet.")
        if action == "logs":
            rc, out, err = self._call(run, "logs", 40)
            return {"text": self.scrub((out + ("\n" + err if err else ""))[-60000:]).strip() or "(keine Ausgabe)"}
        if not run.get("wt") and action == "up":
            raise UserError("Der Arbeitsordner dieses Laufs ist nicht mehr da.")
        if action == "up":                 # Gründe, die dagegen sprechen, sofort sagen; danach läuft es losgelöst
            rc, out, err = self._call(run, "pre", target=target)
            if rc:
                raise UserError(self.scrub(err or out).strip()[:400] or "Starten geht gerade nicht (Exit %s)." % rc)
        self.audit("testenv." + action, run.get("ticket") or "", run=run["id"], agent=run.get("agent"), name=name_of(run["ticket"], self._root(run)), **({"target": target} if target else {}))
        rc, out, err = self._call(run, action, detach=True, target=target)
        if rc or "gestartet" not in out:
            raise UserError("Auf dem Agenten-Rechner liess sich nichts starten: %s" % (self.scrub(err or out)[:300] or "Exit %s" % rc))
        return {"ok": True}

    def left(self, run):
        """Steht zu diesem Lauf noch eine Testumgebung? Für die Frage vor dem Entfernen. Nicht erreichbar heisst: keine Aussage, nichts aufhalten."""
        if not run or not run.get("wt") or self._known(run) is None:
            return False
        try:
            rc, out, _ = self.shell(run, 'head -n 1 "$R/%s.state" 2>/dev/null; true' % key_of(self._root(run)), 15)
        except UserError:
            return False
        return out.strip() not in ("", "gestoppt")


# -- Prüfen eines Rechners (Einstellungen)
def check_script(kube):
    k = tools(kube)["kubectl"]
    ctx = "kubectl%s" % (" --context " + kube["context_q"] if kube.get("context_q") else "")
    can = "can() { r=$(%s --request-timeout=8s auth can-i $* 2>/dev/null | head -n 1); echo \"can:$*:${r:-?}\"; }\n" % k
    return ('P=$("${SHELL:-/bin/sh}" -l -c \'printf "\\n%s" "$PATH"\' 2>/dev/null </dev/null | tail -n 1); [ -n "$P" ] && PATH="$P:$PATH"\n'
            'for t in kubectl helm docker; do command -v $t >/dev/null 2>&1 && echo "tool:$t"; done\n'
            'command -v kubectl >/dev/null 2>&1 || exit 0\n'
            'echo "current:$(kubectl config current-context 2>/dev/null)"\nkubectl config get-contexts -o name 2>/dev/null | head -n 50 | sed "s/^/ctx:/"\n' + can
            + 'can create deployments.apps\ncan delete deployments.apps\ncan create services\ncan get pods\ncan get pods --subresource=log\n'
            + ('echo "other:$(%s --request-timeout=8s --namespace default auth can-i create deployments.apps 2>/dev/null | head -n 1)"\n' % ctx if kube["namespace"] != "default" else "")
            + 'echo "all:$(%s --request-timeout=8s auth can-i \'*\' \'*\' --all-namespaces 2>/dev/null | head -n 1)"\n' % ctx)


def check(kube, shell):
    """Was ein Rechner kann und darf: {steps: [{name, state ok|warn|bad, text}], contexts}. shell(script) -> (rc, out, err)."""
    kube, err = clean_kube(kube)
    if err or not kube:
        raise UserError(err or "Namespace eintragen.")
    rc, out, serr = shell(check_script(dict(kube, context_q=shlex.quote(kube["context"]) if kube["context"] else "")))
    rows = [ln.split(":", 1) for ln in out.splitlines() if ":" in ln]
    tools_ = {v for k, v in rows if k == "tool"}
    ctxs, cur = [v for k, v in rows if k == "ctx" and v], next((v for k, v in rows if k == "current"), "")
    steps = [{"name": "Programme", "state": "ok" if "kubectl" in tools_ else "bad",
              "text": "gefunden: %s" % ", ".join(sorted(tools_)) if tools_ else "weder kubectl, helm noch docker gefunden"}]
    if "kubectl" not in tools_:
        return {"steps": steps, "contexts": []}
    if "helm" not in tools_:
        steps.append({"name": "Helm", "state": "warn", "text": "helm fehlt; die Vorlage «Helm im Namespace» geht dort nicht"})
    want = kube["context"]
    known = want in ctxs if want else bool(cur)
    steps.append({"name": "Kontext", "state": "ok" if known else "bad",
                  "text": (want or "aktueller: %s" % cur) if known else "«%s» gibt es dort nicht" % want if want else "kein aktueller Kontext gesetzt"})
    if known:
        can = dict(v.rsplit(":", 1) for k, v in rows if k == "can" and ":" in v)
        no = [k for k, v in can.items() if v == "no"]
        unknown = [k for k, v in can.items() if v not in ("yes", "no")]
        steps.append({"name": "Rechte in %s" % kube["namespace"], "state": "bad" if unknown or not can else "warn" if no else "ok",
                      "text": "Cluster antwortet nicht oder die Anmeldung ist abgelaufen" if unknown or not can else "fehlt: %s" % ", ".join(no) if no else "darf starten, stoppen und Logs lesen"})
        more = any(k in ("other", "all") and v == "yes" for k, v in rows)
        if not unknown and can:
            steps.append({"name": "Grenze", "state": "warn" if more else "ok", "text": "Dieser Zugang darf auch ausserhalb des Namespace etwas ändern. Für einen Agenten besser ein "
                          "eigener ServiceAccount nur für %s." % kube["namespace"] if more else "keine Rechte in anderen Namespaces gefunden"})
    return {"steps": steps, "contexts": ctxs}
