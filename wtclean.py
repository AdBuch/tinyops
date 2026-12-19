"""Worktrees aufräumen, auf diesem Rechner und auf den Agenten-Rechnern (0.46, Wunsch vom 25.11.).

tinyops legt Worktrees nur unter `.tinyops-wt/` an: Agenten-Läufe (`<Arbeitsordner>/.tinyops-wt/<Lauf>`), IntelliJ und
«Jetzt testen» (`<Checkout>/../.tinyops-wt/<repo>-mr<iid>-<sha>`, `…-run<Lauf>`), Übernehmen (`…/.tinyops-wt/integrate-…`).
- `scan_script(repos)` listet je Repo genau diese Worktrees: Ordner da, Branch, Commit, geänderte Dateien, Alter,
  ob der Commit auf einem Branch oder Remote liegt und (2026.51.7) ob er gepusht ist, also auf einem Remote liegt. Ein Skript je Ort, ein SSH-Aufruf je Agenten-Rechner.
- `clean_script(items)` entfernt nur, was beim Entfernen noch sauber ist und dessen Commit nicht verloren geht
  (`git worktree remove` ohne --force); fehlt der Ordner, räumt `git worktree prune` den Eintrag weg. Branches bleiben.
- Geänderte Worktrees bleiben stehen, mit Grund. Laufende Agenten fasst tinyops nicht an.
- 2026.51.7: `clean_script` meldet je Pfad ok, keep (bleibt mit Grund) oder fail (git hat nicht entfernt). Fehlt die Zeile zu einem
  Pfad, ist das Ergebnis unbestätigt; `area_workspaces` zählt fail und unbestätigt beim Aufräumen von selbst als Fehler.
"""
import re
import shlex

MARK = "/.tinyops-wt/"

_SCAN = r'''now=$(date +%s)
emit() {
  case "$P" in *"/.tinyops-wt/"*) ;; *) return ;; esac
  # 2026.51.7 (Review vom 19.12.): scheitert eine Prüfung, steht eine E-Zeile da (Ort unvollständig), nie ein stiller Ersatzwert
  if [ -d "$P" ]; then E=1
    S=$(git -C "$P" status --porcelain 2>/dev/null); RC=$?
    if [ "$RC" -ne 0 ]; then D=0; printf 'E\t%s\tgit status in %s: Exit %s\n' "$REPO" "$P" "$RC"; else D=$(printf '%s' "$S" | grep -c .); fi
    M=$(stat -c %Y "$P" 2>/dev/null || stat -f %m "$P" 2>/dev/null || echo "$now")
  else E=0; D=0; M=$now; fi
  O=1
  if [ -z "$B" ] && [ -n "$H" ]; then
    R=$(git -C "$REPO" for-each-ref --contains "$H" --count=1 --format=x refs/heads refs/remotes 2>/dev/null); RC=$?
    if [ "$RC" -ne 0 ]; then printf 'E\t%s\tgit for-each-ref für %s: Exit %s\n' "$REPO" "$P" "$RC"; else [ -n "$R" ] || O=0; fi
  fi
  U=0
  if [ -n "$H" ]; then
    R=$(git -C "$REPO" for-each-ref --contains "$H" --count=1 --format=x refs/remotes 2>/dev/null); RC=$?
    if [ "$RC" -ne 0 ]; then printf 'E\t%s\tgit for-each-ref (Remote) für %s: Exit %s\n' "$REPO" "$P" "$RC"; elif [ -n "$R" ]; then U=1; fi
  fi
  printf 'W\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n' "$REPO" "$P" "$B" "$H" "$E" "$D" "$((now - M))" "$O" "$U"
}
for REPO in "$@"; do
  if ! RE=$(git -C "$REPO" rev-parse --git-dir 2>&1); then           # 2026.51.7: fehlt der Checkout (N) oder ist er nicht lesbar (E)?
    if [ -e "$REPO/.git" ]; then printf 'E\t%s\t%s\n' "$REPO" "$(printf '%s' "$RE" | tr '\t\n' '  ' | cut -c1-200)"; else printf 'N\t%s\n' "$REPO"; fi
    continue
  fi
  P=""; B=""; H=""
  if ! git -C "$REPO" worktree list --porcelain > "${TMPDIR:-/tmp}/tinyops-wt.$$" 2> "${TMPDIR:-/tmp}/tinyops-wt.$$.err"; then
    printf 'E\t%s\t%s\n' "$REPO" "$(tr '\t\n' '  ' < "${TMPDIR:-/tmp}/tinyops-wt.$$.err" | cut -c1-200)"     # 2026.51.7: nicht still
    rm -f "${TMPDIR:-/tmp}/tinyops-wt.$$" "${TMPDIR:-/tmp}/tinyops-wt.$$.err"; continue
  fi
  rm -f "${TMPDIR:-/tmp}/tinyops-wt.$$.err"
  echo >> "${TMPDIR:-/tmp}/tinyops-wt.$$"
  while IFS= read -r L; do
    case "$L" in
      "worktree "*) P="${L#worktree }"; B=""; H="" ;;
      "HEAD "*) H="${L#HEAD }" ;;
      "branch "*) B="${L#branch refs/heads/}" ;;
      "") [ -n "$P" ] && emit; P="" ;;
    esac
  done < "${TMPDIR:-/tmp}/tinyops-wt.$$"
  rm -f "${TMPDIR:-/tmp}/tinyops-wt.$$"
done
printf 'Z\tende\n'      # 2026.51.7 (Review vom 19.12.): Abschluss; fehlt er, ist die Ausgabe unvollständig (z. B. gekürzt)
'''

_CLEAN = r'''fail() { printf 'R\t%s\tfail\t%s\n' "$P" "$(printf '%s' "$1" | tr '\t\n' '  ' | cut -c1-200)"; }
clean() {
  REPO=$1; P=$2
  case "$P" in *"/.tinyops-wt/"*) ;; *) printf 'R\t%s\tkeep\tnicht von tinyops\n' "$P"; return ;; esac
  if [ ! -d "$P" ]; then
    git -C "$REPO" worktree prune 2>/dev/null || { fail "prune ging nicht"; return; }
    # 2026.51.7 (Review vom 19.12.): prune lässt gesperrte Einträge stehen und endet trotzdem mit 0; den Eintrag selbst nachsehen
    L=$(git -C "$REPO" worktree list --porcelain 2>/dev/null); RC=$?
    [ "$RC" -eq 0 ] || { fail "git worktree list: Exit $RC"; return; }
    if printf '%s\n' "$L" | grep -Fxq "worktree $P"; then fail "Eintrag bleibt (gesperrt oder nicht entfernt)"; return; fi
    printf 'R\t%s\tok\tEintrag entfernt (Ordner fehlte)\n' "$P"
    return
  fi
  # 2026.51.7 (Review vom 19.12.): jede Prüfung, die selbst scheitert, ist fail (unbestätigt), nie ein fachliches keep
  S=$(git -C "$P" status --porcelain 2>/dev/null); RC=$?
  [ "$RC" -eq 0 ] || { fail "git status: Exit $RC"; return; }
  D=$(printf '%s' "$S" | grep -c .)
  if [ "$D" != "0" ]; then printf 'R\t%s\tkeep\t%s geänderte Dateien\n' "$P" "$D"; return; fi
  B=$(git -C "$P" symbolic-ref -q --short HEAD 2>/dev/null); RC=$?
  [ "$RC" -le 1 ] || { fail "git symbolic-ref: Exit $RC"; return; }
  H=$(git -C "$P" rev-parse HEAD 2>/dev/null); RC=$?
  [ "$RC" -eq 0 ] && [ -n "$H" ] || { fail "git rev-parse HEAD: Exit $RC"; return; }
  if [ -z "$B" ]; then
    C=$(git -C "$REPO" for-each-ref --contains "$H" --count=1 --format=x refs/heads refs/remotes 2>/dev/null); RC=$?
    [ "$RC" -eq 0 ] || { fail "git for-each-ref: Exit $RC"; return; }
    [ -n "$C" ] || { printf 'R\t%s\tkeep\tCommit liegt auf keinem Branch und keinem Remote\n' "$P"; return; }
  fi
  if E=$(cd / && git -C "$REPO" worktree remove "$P" 2>&1); then printf 'R\t%s\tok\tentfernt\n' "$P"
  else fail "$E"; fi
}
'''


def scan_script(repos, quote=shlex.quote):
    """Ein Skript für einen Ort. `repos`: Pfade (lokal) oder Shell-Ausdrücke (`quote` wie agents._q, auf SSH mit $HOME)."""
    return "set -- %s\n%s" % (" ".join(quote(r) for r in repos), _SCAN)


def clean_script(items):
    """items: [(repo, pfad)] mit den Pfaden, wie git sie gemeldet hat (absolut)."""
    calls = "\n".join("clean %s %s" % (shlex.quote(r), shlex.quote(p)) for r, p in items)
    return _CLEAN + calls + "\n"


def parse_scan(out):
    rows, missing = [], []
    for line in (out or "").splitlines():
        f = line.split("\t")
        if f[0] == "N" and len(f) >= 2:
            missing.append(f[1])
        elif f[0] == "W" and len(f) >= 9:
            try:
                rows.append({"repo": f[1], "path": f[2], "branch": f[3], "sha": f[4][:12], "exists": f[5] == "1",
                             "dirty": int(f[6] or 0), "age_s": max(0, int(f[7] or 0)), "on_ref": f[8] == "1",
                             "pushed": (f[9] == "1") if len(f) >= 10 else None})       # 2026.51.7: Commit auf einem Remote (gepusht)
            except ValueError:
                continue
    return rows, missing


def scan_complete(out):
    """Kam die Ausgabe des Scans bis zum Ende an? Ohne Abschlusszeile fehlt ein Teil (abgebrochen oder unterwegs gekürzt)."""
    return any(ln == "Z\tende" for ln in (out or "").splitlines())


def scan_errors(out):
    """2026.51.7 (Review vom 19.12.): Repos, deren `git worktree list` scheiterte: [(Repo, Meldung)]. Ihre Worktrees fehlen im Scan."""
    return [(f[1], f[2].strip() if len(f) > 2 else "") for f in (ln.split("\t") for ln in (out or "").splitlines()) if f[0] == "E" and len(f) >= 2]


def parse_clean(out):
    res = {}
    for line in (out or "").splitlines():
        f = line.split("\t")
        if f[0] == "R" and len(f) >= 4:
            res[f[1]] = {"ok": f[2] == "ok", "fail": f[2] == "fail", "msg": f[3]}     # 2026.51.7: fail = git hat es nicht entfernt
    return res


def kind_of(path):
    """Woher ein Worktree kommt, aus seinem Namen: (art, lauf)."""
    name = path.rstrip("/").rsplit("/", 1)[-1]
    m = re.fullmatch(r"(\d+)(-apply)?", name)
    if m:
        return ("agent" if not m.group(2) else "apply"), int(m.group(1))
    m = re.search(r"-run(\d+)$", name)
    if m:
        return "test", int(m.group(1))
    if re.search(r"-(mr|pr)\d+-[0-9a-f]{6,}$", name):
        return "ide", None
    if name.startswith("integrate"):
        return "integrate", None
    if re.search(r"(?:^|-)u-[a-z0-9][a-z0-9-]*$", name):      # 2026.50.2: Universum (Aggregator u-<name>, Repos <repo>-u-<name>)
        return "universe", None
    return "other", None


# -- 2026.50.2: aufräumen, wenn ein Ticket abgeschlossen ist
def ticket_closed(ticket, open_cards):
    """Abgeschlossen: tinyops kennt das Ticket nicht mehr als offene Aufgabe, oder sie steht auf «Fertig». Ohne Ticket: nie."""
    if not ticket:
        return False
    c = (open_cards or {}).get(ticket)
    return c is None or c.get("stage") == "done"


def universe_name(path):
    """Name des Universums aus einem Worktree-Pfad (u-<name> oder <repo>-u-<name>), sonst leer."""
    name = path.rstrip("/").rsplit("/", 1)[-1]
    m = re.search(r"(?:^|-)u-([a-z0-9][a-z0-9-]*)$", name)
    return m.group(1) if m else ""


def closed_plan(locations, universes, open_cards):
    """Was beim Abschluss weg kann: Universen abgeschlossener Tickets (als Ganzes, mit ihren Umsystemen) und je Ort die sauberen
    Worktrees, deren Lauf zu einem abgeschlossenen Ticket gehört. Worktrees eines Universums laufen über das Universum.
    locations: Ergebnis von App.worktrees()["locations"]; universes: store.uni_all(). Gibt {universes, items, kept} zurück."""
    unis = [u for u in universes or [] if ticket_closed(u.get("key"), open_cards)]
    items, kept = [], []
    for loc in locations or []:
        for w in loc.get("items") or []:
            if w.get("kind") == "universe" or not ticket_closed(w.get("ticket"), open_cards):
                continue
            row = {"loc": loc["id"], "where": loc["name"], "path": w["path"], "ticket": w["ticket"], "branch": w.get("branch") or "", "why": w.get("why") or ""}
            (items if w.get("can") else kept).append(row)
    return {"universes": [{"name": u["name"], "key": u.get("key") or "", "path": u.get("path") or ""} for u in unis], "items": items, "kept": kept}


def busy_of(runs):
    """2026.51.7 (Review vom 18.12.): Worktrees, in denen gerade ein Lauf arbeitet. Eine Fortsetzung arbeitet im Ordner ihres
    Vorgängers (`.tinyops-wt/<alte Nummer>`); der Ordnername allein sagt dann «fertig». Ergibt (Pfade, Laufnummern aus den Ordnernamen)."""
    runs = [r for r in runs or [] if r]
    by_id = {r.get("id"): r for r in runs}
    paths, ids = set(), set()

    def add(wt):
        p = str(wt or "").rstrip("/")
        if not p:
            return
        paths.add(p)
        kind, rid = kind_of(p)
        if kind == "agent" and rid:
            ids.add(rid)
    for r in runs:
        if r.get("status") not in ("läuft", "zugewiesen"):
            continue
        add(r.get("wt"))
        prev = str(r.get("resume_of") or "")
        if prev.isdigit():                     # zugewiesene Fortsetzung: bis zum Start steht der Ordner noch beim Vorgänger
            ids.add(int(prev))
            add((by_id.get(int(prev)) or {}).get("wt"))
    return paths, ids


def transient(why):
    """Bleibt nur für den Moment stehen (ein Lauf arbeitet darin), nicht aus einem bleibenden Grund wie «geändert»."""
    return bool(why) and (why == "ein laufender Lauf arbeitet darin" or bool(re.match(r"^Lauf \d+ (läuft|zugewiesen)$", why)))


def in_use(w, busy):
    """Arbeitet ein laufender Lauf in diesem Worktree (gleicher Pfad oder gleiche Laufnummer im Ordnernamen)?"""
    paths, ids = busy
    kind, rid = kind_of(w["path"])
    return w["path"].rstrip("/") in paths or (kind == "agent" and rid in ids)


def verdict(w, run=None):
    """(kann weg, Grund). Laufende Agenten nie; geänderte nie; ein Commit ohne Branch nie."""
    if run and run.get("status") in ("läuft", "zugewiesen"):
        return False, "Lauf %d %s" % (run["id"], run["status"])
    if not w["exists"]:
        return True, "Ordner fehlt, nur der Eintrag"
    if w["dirty"]:
        return False, "%d geänderte Dateien" % w["dirty"]
    if not w["branch"] and not w["on_ref"]:
        return False, "Commit liegt auf keinem Branch"
    return True, ""
