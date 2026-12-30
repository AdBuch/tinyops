"""Shell-Skripte für einen Lauf, lokal und auf dem Zielhost gleich: Hilfsbefehle für den Agenten (fragen, belegen, berichten),
Worktree oder Export anlegen und aufräumen, Start in tmux, Stand, Bericht, Antworten.

0.40 aus agents.py gelöst; agents.py gibt alle Namen weiter."""
import json
import os
import re
import shlex
from pathlib import Path

import branchmap
import secretscan
import testspot
import unicreate
import unienv
from agent_cmd import _sh_path, clean_text, remote_cmdline
from agent_rules import diff_counts

RUNNER = '''R="$HOME/.tinyops/runs"
ID="$1"
export R ID
{ "${SHELL:-/bin/sh}" -l -c 'PATH="$R/bin:$PATH"; TINYOPS_RUN_DIR="$R"; TINYOPS_RUN_ID="$ID"; PYTHONUNBUFFERED=1; export PATH TINYOPS_RUN_DIR TINYOPS_RUN_ID PYTHONUNBUFFERED; exec sh "$R/$ID.cmd"'; echo $? > "$R/$ID.exit.tmp"; mv "$R/$ID.exit.tmp" "$R/$ID.exit"; } 2>&1 | tee "$R/$ID.log"
'''


# ------------------------------------------------------------------ Hilfsskripte für den Agenten (0.18): fragen, belegen, berichten
# Sie liegen in $R/bin und stehen im PATH des Laufs. Reines POSIX-sh, ohne Python, damit sie auf jedem Zielhost laufen.
_HELPER_HEAD = r'''#!/bin/sh
R="${TINYOPS_RUN_DIR:-$HOME/.tinyops/runs}"; N="${TINYOPS_RUN_ID:-}"
case "$N" in ""|*[!0-9]*) echo "tinyops: TINYOPS_RUN_ID fehlt, das geht nur in einem Lauf aus tinyops." >&2; exit 2;; esac
j() { printf '%s' "$1" | tr '\n\r\t' '   ' | tr -d '\000-\037' | sed 's/\\/\\\\/g; s/"/\\"/g'; }
'''


HELPERS = {
    "tinyops-ask": _HELPER_HEAD + r'''# tinyops-ask [-n] [-d] [-t SEK] "Frage" ["Option" ...]   fragt den Menschen in tinyops und gibt die Antwort aus
# -d: eine Entscheidung (wird im Bericht und im Review als Entscheidung festgehalten)
# tinyops-ask --wait NR [-t SEK]                     wartet weiter auf die Antwort zu Frage NR
# Exit 3: noch keine Antwort nach SEK Sekunden (Standard 100). Dann mit --wait NR weiter warten, nicht neu fragen.
wait=1; to="${TINYOPS_ASK_TIMEOUT:-100}"; K=""; dec=false
while [ $# -gt 0 ]; do case "$1" in -n) wait=0; shift;; -d) dec=true; shift;; -t) to="$2"; shift 2;; --wait) K="$2"; shift 2;; *) break;; esac; done
case "$to" in ""|*[!0-9]*) to=100;; esac
if [ -z "$K" ]; then
  [ -n "$1" ] || { echo 'Aufruf: tinyops-ask [-n] [-t SEK] "Frage" ["Option" ...]' >&2; exit 2; }
  K=$(( $(cat "$R/$N.qn" 2>/dev/null || echo 0) + 1 )); echo "$K" > "$R/$N.qn"
  Q=$(j "$1"); shift; O=""
  for o in "$@"; do O="$O${O:+, }\"$(j "$o")\""; done
  b=true; [ "$wait" = 1 ] || b=false
  printf '{"id": %d, "question": "%s", "options": [%s], "blocking": %s, "decision": %s, "ts": %s}\n' "$K" "$Q" "$O" "$b" "$dec" "$(date +%s)" > "$R/$N.question.tmp" && mv "$R/$N.question.tmp" "$R/$N.question.json"
  [ "$wait" = 1 ] || { echo "$K"; exit 0; }
  echo "[tinyops] Frage $K gestellt. Warte auf die Antwort in tinyops ..." >&2
fi
case "$K" in ""|*[!0-9]*) echo "tinyops-ask: Fragenummer fehlt" >&2; exit 2;; esac
t=0
while [ ! -f "$R/$N.answer.$K" ]; do
  if [ "$to" -gt 0 ] && [ "$t" -ge "$to" ]; then echo "[tinyops] Noch keine Antwort auf Frage $K. Weiter warten mit: tinyops-ask --wait $K" >&2; exit 3; fi
  sleep 2; t=$((t + 2))
done
cat "$R/$N.answer.$K"
''',
    "tinyops-check": _HELPER_HEAD + r'''# tinyops-check BEFEHL [ARG ...]   führt den Befehl aus und hält Befehl, Exit-Code und Dauer als Beleg fest
[ $# -gt 0 ] || { echo "Aufruf: tinyops-check BEFEHL [ARG ...]" >&2; exit 2; }
t0=$(date +%s); "$@"; rc=$?; t1=$(date +%s)
printf '{"cmd": "%s", "exit": %d, "secs": %d, "ts": %d}\n' "$(j "$*")" "$rc" $((t1 - t0)) "$t1" >> "$R/$N.checks"
echo "[tinyops-check] Exit $rc nach $((t1 - t0)) s: $*" >&2
exit $rc
''',
    "tinyops-ak": _HELPER_HEAD + r'''# tinyops-ak NR erfüllt|offen|unklar ["Beleg oder Grund"]   meldet den Stand eines Akzeptanzkriteriums (AK1, AK2 …) an tinyops
# Auch: ok, erfuellt, done | offen, open, fail | unklar, unclear. Die letzte Meldung je Kriterium gilt.
k=$(printf '%s' "$1" | sed 's/^[Aa][Kk]//')
case "$k" in ""|*[!0-9]*) echo 'Aufruf: tinyops-ak NR erfüllt|offen|unklar ["Beleg oder Grund"]' >&2; exit 2;; esac
case "$2" in ok|OK|erf*|done|ja|pass*) s=ok;; offen|open|fail*|nein|nicht*) s=open;; unklar|unclear|block*|"?") s=unclear;;
  *) echo 'tinyops-ak: Stand fehlt. Erlaubt: erfüllt, offen, unklar' >&2; exit 2;; esac
printf '{"n": %d, "state": "%s", "note": "%s", "ts": %s}\n' "$k" "$s" "$(j "$3" | cut -c1-400)" "$(date +%s)" >> "$R/$N.ak"
echo "[tinyops] AK$k: $s" >&2
''',
    "tinyops-manual": _HELPER_HEAD + r'''# tinyops-manual "Schritt" "Erwartet"   beschreibt einen Testschritt, den der Mensch von Hand ausführt (Oberfläche, Ablauf, Daten)
[ -n "$1" ] || { echo 'Aufruf: tinyops-manual "Was tun" "Was soll passieren"' >&2; exit 2; }
printf '{"step": "%s", "expect": "%s", "ts": %s}\n' "$(j "$1" | cut -c1-300)" "$(j "$2" | cut -c1-300)" "$(date +%s)" >> "$R/$N.manual"
echo "[tinyops] manueller Testschritt notiert" >&2
''',
    "tinyops-finding": _HELPER_HEAD + r'''# tinyops-finding DATEI ZEILE "Befund" [hoch|mittel|klein]   hält einen Review-Befund mit Ort fest (0.42)
# ZEILE: Zeile der neuen Fassung (42), ein Bereich (42-48), eine Zeile der alten Fassung, etwa eine entfernte (alt:17, alt:17-19),
# oder - für einen Befund ohne Zeile (2026.51.5). tinyops legt daraus Entwürfe in GitLab an, wenn der Mensch das will.
[ $# -ge 3 ] || { echo 'Aufruf: tinyops-finding DATEI ZEILE|VON-BIS|alt:ZEILE|- "Befund" [hoch|mittel|klein]' >&2; exit 2; }
l="$2"; sd=new; e=0
case "$l" in alt:?*|old:?*) sd=old; l="${l#*:}";; neu:?*|new:?*) l="${l#*:}";; esac
case "$l" in -|"") l=0;; *-*) e="${l#*-}"; l="${l%%-*}";; esac
case "$l$e" in ""|*[!0-9]*) echo "tinyops-finding: ZEILE ist eine Zahl, VON-BIS, alt:ZEILE oder -" >&2; exit 2;; esac
[ "$e" -gt 0 ] && [ "$e" -lt "$l" ] && { t=$l; l=$e; e=$t; }
[ "$e" -gt "$l" ] || e=0
case "${4:-mittel}" in hoch|high|blocker) s=hoch;; klein|low|nit|hinweis) s=klein;; *) s=mittel;; esac
printf '{"path": "%s", "line": %d, "end": %d, "side": "%s", "text": "%s", "severity": "%s", "ts": %s}\n' "$(j "$1" | cut -c1-300)" "$l" "$e" "$sd" "$(j "$3" | cut -c1-2000)" "$s" "$(date +%s)" >> "$R/$N.findings"
echo "[tinyops] Befund notiert: $1:$2 ($s)" >&2
''',
    "tinyops-say": _HELPER_HEAD + r'''# tinyops-say [--frage|--einwand] ROLLE "Nachricht"   schreibt über tinyops an einen anderen Agenten dieser Aufgabe (2026.51.2, 2026.53.11)
# tinyops-say --antwort NR "Text"   antwortet auf eine Nachricht; --einig NR "Text" stimmt zu und schliesst das Gespräch.
# ROLLE: koordinator, planer, entwickler, reviewer, tester oder alle (nur Hinweise). Ohne Angabe ist es ein Hinweis.
bad() { echo "tinyops-say: $1" >&2; echo 'Aufruf: tinyops-say [--frage|--einwand] koordinator|planer|entwickler|reviewer|tester|alle "Nachricht"  oder  tinyops-say --antwort|--einig NR "Text"' >&2
  printf '{"to": "?", "text": "%s", "ts": %s}\n' "$(j "$1")" "$(date +%s)" >> "$R/$N.say"; exit 2; }
k=hinweis; re=; end=false
case "$1" in --frage|-f) k=frage; shift;; --einwand|-e) k=einwand; shift;; --hinweis) shift;; --antwort|-a) re=1; shift;; --einig) re=1; end=true; shift;; -*) bad "unbekannte Option";; esac
if [ -n "$re" ]; then
  re=${1#Nr.}; re=$(echo "$re" | tr -d ' #'); case "$re" in *[!0-9.]*|""|.*|*.|*.*.*) bad "die Nummer der Nachricht fehlt, zum Beispiel 12.0";; *.*) ;; *) bad "die Nummer der Nachricht fehlt, zum Beispiel 12.0";; esac
  [ "$end" = true ] || [ -n "$2" ] || bad "Text fehlt"
  printf '{"to": "alle", "re": "%s", "end": %s, "text": "%s", "ts": %s}\n' "$re" "$end" "$(j "${2:-einverstanden}" | cut -c1-4000)" "$(date +%s)" >> "$R/$N.say"
  echo "[tinyops] Antwort auf Nr. $re notiert." >&2; exit 0
fi
case "$1" in koordinator|coordinator|Koordinator|planer|plan|entwickler|develop|dev|reviewer|review|tester|test|alle|all|Planer|Entwickler|Reviewer|Tester|Alle) ;; *) bad "unbekannte Rolle";; esac
[ -n "$2" ] || bad "Nachricht fehlt"
case "$k:$1" in hinweis:*) ;; *:alle|*:all|*:Alle) bad "eine Frage oder ein Einwand geht an genau eine Rolle";; esac
printf '{"to": "%s", "kind": "%s", "text": "%s", "ts": %s}\n' "$1" "$k" "$(j "$2" | cut -c1-4000)" "$(date +%s)" >> "$R/$N.say"
case "$k" in hinweis) echo "[tinyops] Hinweis an $1 notiert; geht mit der nächsten Übergabe mit." >&2;;
  *) echo "[tinyops] Notiert. tinyops stellt es nach deinem Lauf zu; schliess ab, was ohne Antwort geht, und beende den Lauf. Die Antwort kommt in diese Sitzung." >&2;; esac
''',
    "tinyops-branch": _HELPER_HEAD + r'''# tinyops-branch [zeigen]              zeigt Branch, Ausgangsstand, gepusht, offene Änderungen und die Worktrees dieses Repos (2026.51.9)
# tinyops-branch übernehmen "Grund"   schlägt dem Menschen vor, deinen Agent-Branch zu übernehmen; tinyops prüft und zeigt es auf der Branch-Karte.
# tinyops-branch anlegen [--wechseln] NAME ["Grund"]   legt agent/NAME beim aktuellen Commit an (2026.52.1); mit --wechseln stehst du danach
#   darauf (nur von einem Agent-Branch aus). tinyops führt ihn auf der Branch-Karte bei deinem Lauf.
# Es merged nichts, löscht nichts, überschreibt keinen Branch und pusht nichts. Übernehmen macht der Mensch.
export GIT_OPTIONAL_LOCKS=0
git rev-parse --is-inside-work-tree >/dev/null 2>&1 || { echo "tinyops-branch: hier ist kein Git-Worktree (im Arbeitsordner des Laufs aufrufen)." >&2; exit 2; }
br=$(git symbolic-ref -q --short HEAD 2>/dev/null); sha=$(git rev-parse --short HEAD 2>/dev/null)
B=$(cat "$R/$N.base" 2>/dev/null); ahead=""
[ -n "$B" ] && ahead=$(git rev-list --count "$B..HEAD" 2>/dev/null)
dirty=$(git status --porcelain 2>/dev/null | wc -l | tr -d ' ')
case "${1:-zeigen}" in
  zeigen|show|karte|map)
    echo "Ort: $(uname -n 2>/dev/null)"
    echo "Arbeitsordner: $(git rev-parse --show-toplevel)"
    echo "Branch: ${br:-(kein Branch ausgecheckt, detached HEAD)} bei $sha"
    [ -n "$B" ] && echo "Ausgangsstand: $(git rev-parse --short "$B" 2>/dev/null), ${ahead:-?} Commits darüber"
    if [ -z "$(git for-each-ref --contains HEAD --format=x refs/remotes 2>/dev/null | head -n 1)" ]; then echo "Gepusht: nein (Commit liegt auf keinem Remote-Branch, den git hier kennt)"; else echo "Gepusht: ja"; fi
    echo "Offene Änderungen: $dirty Dateien"
    echo "Worktrees dieses Repos:"
    git worktree list 2>/dev/null | sed 's/^/  /'
    echo "Agent-Branches hier: $(git for-each-ref --format='%(refname:short)' 'refs/heads/agent/' 2>/dev/null | head -n 20 | tr '\n' ' ')"
    ;;
  übernehmen|uebernehmen|adopt|propose|vorschlagen)
    # Nur Fakten erheben und weitergeben; ob sich der Vorschlag übernehmen lässt, entscheidet tinyops (branchmap.problems).
    [ -n "$2" ] || { echo 'Aufruf: tinyops-branch übernehmen "Grund (was fertig ist, welche Belege)"' >&2; exit 2; }
    printf '{"branch": "%s", "sha": "%s", "ahead": %d, "dirty": %d, "reason": "%s", "ts": %s}\n' "$(j "$(printf '%s' "$br" | cut -c1-200)")" \
      "$(git rev-parse HEAD)" "${ahead:--1}" "${dirty:-0}" "$(j "$(printf '%s' "$2" | tr '\n\r\t' '   ' | cut -c1-1000)")" "$(date +%s)" >> "$R/$N.branch"
    echo "[tinyops] Vorschlag notiert: ${br:-detached HEAD} bei $sha, ${ahead:-?} Commits über dem Ausgangsstand, $dirty offene Änderungen." >&2
    echo "[tinyops] Übernehmen lässt sich nur ein Agent-Branch (agent/…) ohne offene Änderungen mit Commits; die Branch-Karte sagt, was fehlt." >&2
    ;;
  anlegen|create|neu|new)
    # Nur unter agent/, kein Überschreiben, kein Push (E27). Was davon auf der Karte steht, prüft tinyops noch einmal (branchmap.agent_branch_ok).
    shift; sw=0; n=""; why=""
    for a in "$@"; do case "$a" in --wechseln|-w|--switch) sw=1;; *) if [ -z "$n" ]; then n="$a"; elif [ -z "$why" ]; then why="$a"; fi;; esac; done
    [ -n "$n" ] || { echo 'Aufruf: tinyops-branch anlegen [--wechseln] NAME ["Grund"]   (NAME ohne oder mit agent/ davor)' >&2; exit 2; }
    case "$n" in agent/*) ;; *) n="agent/$n";; esac
    ok=1
    case "$n" in @@BAD@@) ok=0;; esac
    [ "$(printf '%s\n' "$n" | wc -l | tr -d ' ')" = 1 ] && printf '%s\n' "$n" | grep -Eq '@@ERE@@' || ok=0
    git check-ref-format --branch "$n" >/dev/null 2>&1 || ok=0
    [ $ok = 1 ] || { echo "tinyops-branch: «$n» geht nicht als Branch-Name (nur Buchstaben, Ziffern, . _ - /, unter agent/)." >&2; exit 2; }
    git rev-parse -q --verify HEAD >/dev/null 2>&1 || { echo "tinyops-branch: noch kein Commit, von dem der Branch abzweigen kann." >&2; exit 2; }
    git show-ref -q --verify "refs/heads/$n" && { echo "tinyops-branch: $n gibt es schon; tinyops überschreibt keinen Branch." >&2; exit 2; }
    if [ $sw = 1 ]; then
      case "$br" in @@SWITCH@@) ;; *) echo "tinyops-branch: --wechseln nur von deinem Agent-Branch aus (hier: ${br:-detached HEAD}); ohne --wechseln wird nur angelegt." >&2; exit 2;; esac
      git checkout -q -b "$n"; rc=$?
    else
      git branch --no-track "$n" HEAD; rc=$?
    fi
    # Review vom 21.12.: Meldet git einen Fehler (z. B. ein Hook), zählt, was tatsächlich da ist: kein Branch heisst sicherer Fehlschlag (Exit 1),
    # ein angelegter Branch wird eingetragen, wie er steht, und als Teilerfolg gemeldet (Exit 4).
    if [ $rc != 0 ]; then
      git show-ref -q --verify "refs/heads/$n" || { echo "tinyops-branch: git konnte $n nicht anlegen (Exit $rc); es ist nichts angelegt." >&2; exit 1; }
      if [ "$(git symbolic-ref -q --short HEAD 2>/dev/null)" = "$n" ]; then sw=1; else sw=0; fi
    fi
    made=$(git rev-parse "refs/heads/$n")
    # Review vom 21.12.: Ist der Eintrag nicht geschrieben, steht der Branch trotzdem; das ist ein Teilerfolg, kein Erfolg (Exit 4)
    if ! printf '{"created": "%s", "sha": "%s", "from": "%s", "switched": %d, "reason": "%s", "ts": %s}\n' "$(j "$n")" "$made" \
      "$(j "$(printf '%s' "$br" | cut -c1-200)")" "$sw" "$(j "$(printf '%s' "$why" | tr '\n\r\t' '   ' | cut -c1-300)")" "$(date +%s)" >> "$R/$N.branch" 2>/dev/null; then
      echo "tinyops-branch: $n ist angelegt$( [ $sw = 1 ] && echo ' und ausgecheckt'), aber nicht bei tinyops eingetragen ($R/$N.branch nicht schreibbar). Nicht erneut anlegen; sag es im Bericht." >&2
      exit 4
    fi
    if [ $rc != 0 ]; then
      echo "tinyops-branch: $n ist angelegt$( [ $sw = 1 ] && echo ' und ausgecheckt' || echo ', aber nicht ausgecheckt') und eingetragen; git meldete trotzdem Exit $rc (z. B. ein Hook). Nicht erneut anlegen; sag es im Bericht." >&2
      exit 4
    fi
    if [ $sw = 1 ]; then echo "[tinyops] $n bei $sha angelegt, du stehst jetzt darauf. Nicht gepusht." >&2
    else echo "[tinyops] $n bei $sha angelegt; du bleibst auf ${br:-detached HEAD}. Nicht gepusht." >&2; fi
    ;;
  *) echo 'Aufruf: tinyops-branch [zeigen] | tinyops-branch übernehmen "Grund" | tinyops-branch anlegen [--wechseln] NAME ["Grund"]' >&2; exit 2;;
esac
''',
    "tinyops-env": _HELPER_HEAD + r'''# tinyops-env [zeigen]   zeigt das Universum dieser Aufgabe: Umsysteme, Ordner, Repos, Ports, Nachziehen (Stand beim Start des Laufs, 2026.52.3)
# tinyops-env logs [-u NAME] [-n ZEILEN] [DIENST ...]   letzte Zeilen der Umsysteme (docker compose logs), nur auf dem Rechner des Universums
# tinyops-env starten [-u NAME] [-t SEK] ["Grund"]   bittet tinyops, die Umsysteme zu starten, und wartet auf die Antwort (2026.52.4)
# tinyops-env starten --wait K [-t SEK]   wartet weiter auf die Antwort zu Bitte K. Exit 0 ok, 1 abgelehnt oder Fehler, 3 noch keine Antwort.
# tinyops-env anlegen [-v VORLAGE] [-t SEK] ["Grund"]   bittet tinyops, das Universum dieser Aufgabe anzulegen (2026.53.3); --wait K wie oben.
# tinyops-env test start|status|logs|stop   Testumgebung dieses Laufs auf diesem Rechner (Helm, Compose …), Befehle aus den Einstellungen (2026.53.8)
#   Exit 0 ok (tinyops-env zeigt es dann), 1 abgelehnt oder Fehler, 3 noch keine Antwort, 4 unklar (nicht nochmals anlegen), 5 nicht hier.
# Sonst liest es nur: stoppen, entfernen und bearbeiten macht tinyops (Universen). Es läuft mit deinen Rechten, ohne Zugangsdaten von tinyops.
F="$R/$N.@@FILE@@"; T=$(printf '\t')
one() { [ "$(printf '%s\n' "$1" | wc -l | tr -d ' ')" = 1 ] && printf '%s\n' "$1" | grep -Eq "$2"; }
# Bitte K schreiben (Nummern gemeinsam für starten und anlegen): ask AKTION UNIVERSUM VORLAGE GRUND
ask() {
  P=$(cat "$R/$N.envn" 2>/dev/null || echo 0); case "$P" in ""|*[!0-9]*) P=0;; esac
  if [ "$P" -gt 0 ] && [ ! -f "$R/$N.@@RES@@.$P" ]; then echo "tinyops-env: Bitte $P ist noch offen. Weiter warten mit: tinyops-env $1 --wait $P" >&2; exit 3; fi
  K=$((P + 1)); [ "$K" -le @@MAXID@@ ] || { echo "tinyops-env: zu viele Bitten in diesem Lauf" >&2; exit 2; }
  echo "$K" > "$R/$N.envn"
  printf '{"id": %d, "action": "%s", "universe": "%s", "variant": "%s", "reason": "%s", "ts": %s}\n' "$K" "$1" "$(j "$2")" "$(j "$3")" "$(j "$(printf '%s' "$4" | head -c 300)")" "$(date +%s)" > "$R/$N.@@REQ@@.tmp" \
    && mv "$R/$N.@@REQ@@.tmp" "$R/$N.@@REQ@@" || { rm -f "$R/$N.@@REQ@@.tmp" 2>/dev/null; echo "$P" > "$R/$N.envn"; if [ "$1" = starten ]; then w=gestartet; else w=angelegt; fi; echo "tinyops-env: Bitte nicht geschrieben; es ist nichts $w." >&2; exit 1; }
}
# auf die Antwort zu Bitte K warten: answer AKTION K SEK
answer() {
  case "$2" in ""|*[!0-9]*) echo "tinyops-env: Nummer der Bitte fehlt" >&2; exit 2;; esac
  t=0
  while [ ! -f "$R/$N.@@RES@@.$2" ]; do
    if [ "$3" -gt 0 ] && [ "$t" -ge "$3" ]; then echo "[tinyops] Noch keine Antwort auf Bitte $2. Weiter warten mit: tinyops-env $1 --wait $2" >&2; exit 3; fi
    sleep 2; t=$((t + 2))
  done
  cat "$R/$N.@@RES@@.$2"
  case "$(head -n 1 "$R/$N.@@RES@@.$2")" in ok) exit 0;; unklar) exit 4;; *) exit 1;; esac
}
case "${1:-zeigen}" in
  zeigen|show|anzeigen)
    if [ ! -s "$F" ]; then echo "Zu dieser Aufgabe kannte tinyops beim Start des Laufs kein Universum. Anlegen: tinyops-env anlegen (nur auf dem Rechner von tinyops)."; exit 0; fi
    grep -v '^@' "$F"
    ;;
  logs|log)
    shift; u=""; n=@@TAIL@@
    while [ $# -gt 0 ]; do case "$1" in
      -u|-n) [ $# -ge 2 ] || { echo "tinyops-env: $1 braucht einen Wert" >&2; exit 2; }; if [ "$1" = -u ]; then u="$2"; else n="$2"; fi; shift 2;;
      --) shift; break;;
      -*) echo "tinyops-env: unbekannte Option $1" >&2; exit 2;;
      *) break;;
    esac; done
    case "$n" in ""|*[!0-9]*) echo "tinyops-env: -n ist eine Zahl von 1 bis @@MAX@@" >&2; exit 2;; esac
    n=$(printf '%s' "$n" | sed 's/^0*//'); case "$n" in ""|?????*) echo "tinyops-env: -n ist eine Zahl von 1 bis @@MAX@@" >&2; exit 2;; esac
    [ "$n" -le @@MAX@@ ] || { echo "tinyops-env: -n ist eine Zahl von 1 bis @@MAX@@" >&2; exit 2; }
    for s in "$@"; do one "$s" '@@SVC@@' || { echo "tinyops-env: «$s» ist kein Name eines Dienstes" >&2; exit 2; }; done
    if [ -n "$u" ]; then
      one "$u" '@@NAME@@' || { echo "tinyops-env: «$u» ist kein Name eines Universums" >&2; exit 2; }
      line=$(grep "^@compose${T}tinyops-$u${T}" "$F" 2>/dev/null | head -n 1)
    else
      line=$(grep "^@compose${T}" "$F" 2>/dev/null | head -n 1)
    fi
    [ -n "$line" ] || { echo "tinyops-env: kein Universum mit Umsystemen zu dieser Aufgabe${u:+ unter dem Namen $u}; tinyops-env zeigt, was es gibt." >&2; exit 2; }
    p=$(printf '%s\n' "$line" | cut -f2); f=$(printf '%s\n' "$line" | cut -f3-)
    [ -f "$f" ] || { echo "tinyops-env: Das Universum liegt nicht auf diesem Rechner ($(uname -n 2>/dev/null)); seine Logs gibt es dort, in tinyops unter Universen." >&2; exit 5; }
    command -v docker >/dev/null 2>&1 || { echo "tinyops-env: docker fehlt hier; die Logs gibt es in tinyops unter Universen." >&2; exit 5; }
    exec docker compose -p "$p" -f "$f" logs --no-color --tail "$n" "$@"
    ;;
  starten|start)
    shift; u=""; K=""; to="${TINYOPS_ENV_TIMEOUT:-900}"
    while [ $# -gt 0 ]; do case "$1" in
      -u|-t|--wait) [ $# -ge 2 ] || { echo "tinyops-env: $1 braucht einen Wert" >&2; exit 2; }
        case "$1" in -u) u="$2";; -t) to="$2";; *) K="$2";; esac; shift 2;;
      --) shift; break;;
      -*) echo "tinyops-env: unbekannte Option $1" >&2; exit 2;;
      *) break;;
    esac; done
    case "$to" in ""|*[!0-9]*) to=900;; esac
    if [ -z "$K" ]; then
      [ -s "$F" ] || { echo "tinyops-env: Zu dieser Aufgabe kannte tinyops beim Start des Laufs kein Universum. Anlegen: tinyops-env anlegen." >&2; exit 2; }
      if [ -n "$u" ]; then
        one "$u" '@@NAME@@' || { echo "tinyops-env: «$u» ist kein Name eines Universums" >&2; exit 2; }
        line=$(grep "^@compose${T}tinyops-$u${T}" "$F" 2>/dev/null | head -n 1)
      else
        line=$(grep "^@compose${T}" "$F" 2>/dev/null | head -n 1)
      fi
      [ -n "$line" ] || { echo "tinyops-env: kein Universum mit Umsystemen zu dieser Aufgabe${u:+ unter dem Namen $u}; tinyops-env zeigt, was es gibt." >&2; exit 2; }
      f=$(printf '%s\n' "$line" | cut -f3-)
      [ -f "$f" ] || { echo "tinyops-env: Das Universum liegt nicht auf diesem Rechner ($(uname -n 2>/dev/null)). Starten geht nur für Agenten auf dem Rechner von tinyops; frag mit tinyops-ask." >&2; exit 5; }
      name=$(printf '%s\n' "$line" | cut -f2 | sed 's/^tinyops-//')
      ask starten "$name" "" "$*"
      echo "[tinyops] Bitte $K: Universum $name starten. tinyops sieht alle 30 s nach; warte auf die Antwort ..." >&2
    fi
    answer starten "$K" "$to"
    ;;
  anlegen|create)
    shift; v=""; K=""; to="${TINYOPS_ENV_TIMEOUT:-900}"
    while [ $# -gt 0 ]; do case "$1" in
      -v|-t|--wait) [ $# -ge 2 ] || { echo "tinyops-env: $1 braucht einen Wert" >&2; exit 2; }
        case "$1" in -v) v="$2";; -t) to="$2";; *) K="$2";; esac; shift 2;;
      --) shift; break;;
      -*) echo "tinyops-env: unbekannte Option $1" >&2; exit 2;;
      *) break;;
    esac; done
    case "$to" in ""|*[!0-9]*) to=900;; esac
    if [ -z "$K" ]; then
      [ -f "$R/$N.@@LOCAL@@" ] || { echo "tinyops-env: Anlegen geht nur für Agenten auf dem Rechner von tinyops; frag mit tinyops-ask." >&2; exit 5; }
      if [ -n "$v" ]; then one "$v" '@@VAR@@' || { echo "tinyops-env: «$v» ist keine Kennung einer Vorlage" >&2; exit 2; }; fi
      ask anlegen "" "$v" "$*"
      echo "[tinyops] Bitte $K: Universum dieser Aufgabe anlegen${v:+ mit der Vorlage $v}. tinyops sieht alle 30 s nach; warte auf die Antwort ..." >&2
    fi
    answer anlegen "$K" "$to"
    ;;
  test)
    T="$R/$N.@@TEST@@"
    case "${3:-}" in "") z=;; k8s|cluster) z=cluster;; compose) z=compose;; *) echo "Ziel: k8s oder compose" >&2; exit 2;; esac
    if [ -n "$z" ] && ! grep -qx "# Ziel: $z" "$T" 2>/dev/null; then T="$R/$N.test$z"; [ -s "$T" ] || { echo "tinyops-env: Dieses Ziel ist für das Projekt oder diesen Rechner nicht eingerichtet." >&2; exit 5; }; fi
    [ -s "$T" ] || { echo "tinyops-env: Für diesen Lauf ist keine Testumgebung eingerichtet (kein Arbeitsordner mit Repository, oder in tinyops fehlen Befehle oder Namespace). Schreib in den Bericht, was du deshalb nicht prüfen konntest." >&2; exit 5; }
    case "${2:-status}" in start|starten|up) a=up;; stop|stoppen|down) a=down;; logs|log) a=logs;; status) a=status;; *) echo "Aufruf: tinyops-env test start|status|logs|stop" >&2; exit 2;; esac
    TINYOPS_RUN_DIR="$R" exec sh "$T" "$a"
    ;;
  *) echo 'Aufruf: tinyops-env test start [k8s|compose] | tinyops-env test status|logs|stop | tinyops-env [zeigen] | tinyops-env logs [-u NAME] [-n ZEILEN] [DIENST ...] | tinyops-env starten [-u NAME] ["Grund"] | tinyops-env anlegen [-v VORLAGE] ["Grund"]' >&2; exit 2;;
esac
''',
    "tinyops-report": _HELPER_HEAD + r'''# tinyops-report < bericht.md   oder   tinyops-report "Text"   speichert den Ergebnisbericht (Markdown, höchstens 20 KB)
if [ $# -gt 0 ]; then printf '%s\n' "$*"; else cat; fi | head -c 20000 > "$R/$N.summary.md.tmp" && mv "$R/$N.summary.md.tmp" "$R/$N.summary.md"
echo "[tinyops] Bericht gespeichert." >&2
''',
}

# 2026.52.1, Review vom 21.12.: die Regeln für «anlegen» kommen aus dem Fachbereich (branchmap), damit Skript und Einsammeln dasselbe prüfen
HELPERS["tinyops-branch"] = (HELPERS["tinyops-branch"].replace("@@BAD@@", branchmap.sh_case(branchmap.AGENT_BRANCH_BAD))
                             .replace("@@ERE@@", branchmap.AGENT_BRANCH_ERE).replace("@@SWITCH@@", branchmap.SWITCH_FROM))
# 2026.52.3: dasselbe für tinyops-env, die Regeln kommen aus unienv
HELPERS["tinyops-env"] = (HELPERS["tinyops-env"].replace("@@FILE@@", unienv.FILE).replace("@@TAIL@@", str(unienv.DEFAULT_TAIL))
                          .replace("@@MAX@@", str(unienv.MAX_TAIL)).replace("@@SVC@@", unienv.SERVICE_ERE).replace("@@NAME@@", unienv.NAME_ERE)
                          .replace("@@REQ@@", unienv.REQ).replace("@@RES@@", unienv.RES).replace("@@MAXID@@", str(unienv.MAX_ID))
                          .replace("@@LOCAL@@", unienv.LOCAL).replace("@@TEST@@", testspot.FILE).replace("@@VAR@@", unicreate.VARIANT_ERE))


# ------------------------------------------------------------------ Dateien zum Lauf (2026.52.3): was die App dem Lauf beim Start mitgibt
RUN_FILE_RE = re.compile(r"^[a-z]{1,20}$")
_RESERVED = {"cmd", "prompt", "log", "exit", "wd", "base", "init", "qn", "checks", "ak", "manual", "findings", "say", "branch", "hb", "pid", "spec",
             "envreq", "envres", "envn"}       # envlocal (2026.53.3) schreibt nur area_universe.universe_run_files, für lokale Agenten


def run_files(port, r):
    """Fragt den Port der App (Service.run_files) nach {Name: Text} für $R/<nr>.<Name>. Ein Fehler hält keinen Start auf."""
    try:
        got = port(r) or {}
    except Exception:          # noqa: BLE001  (eine Zugabe: der Lauf startet trotzdem, nur ohne die Datei)
        return {}
    return {k: str(v)[:40000] for k, v in got.items() if isinstance(k, str) and RUN_FILE_RE.fullmatch(k) and k not in _RESERVED} if isinstance(got, dict) else {}


def run_files_script(files):
    """Shell für den Start auf dem Zielhost: schreibt jede Datei als Heredoc nach $R/$ID.<Name>. Erwartet R und ID."""
    out = []
    for name, text in sorted((files or {}).items()):
        d = _delim(text)
        out.append("cat > \"$R/$ID.%s\" <<'%s'\n%s\n%s" % (name, d, text.rstrip("\n"), d))
    return "\n".join(out) + "\n" if out else ""


def write_run_files(run_dir, rid, files):
    """Dasselbe lokal; Fehler beim Schreiben sind still (die Datei ist eine Zugabe)."""
    for name, text in (files or {}).items():
        try:
            Path(run_dir).mkdir(parents=True, exist_ok=True)
            (Path(run_dir) / ("%d.%s" % (int(rid), name))).write_text(text.rstrip("\n") + "\n", encoding="utf-8", newline="\n")
        except OSError:
            pass


# 2026.52.4: Bitte und Antwort für `tinyops-env starten`, nur lokal (das Universum liegt auf dem Rechner von tinyops)
def read_run_file(run_dir, rid, name, limit=4000):
    """$R/<nr>.<Name> lesen, oder "" (fehlt, nicht lesbar)."""
    try:
        return (Path(run_dir) / ("%d.%s" % (int(rid), name))).read_text(encoding="utf-8", errors="replace")[:limit]
    except OSError:
        return ""


def write_run_reply(run_dir, rid, name, text):
    """$R/<nr>.<Name> erst als .tmp, dann umbenennen: das Skript wartet auf die Datei und darf nie eine halbe lesen. False bei Fehler."""
    f = Path(run_dir) / ("%d.%s" % (int(rid), name))
    try:
        tmp = f.with_name(f.name + ".tmp")
        tmp.write_text(str(text).rstrip("\n") + "\n", encoding="utf-8", newline="\n")
        os.replace(tmp, f)
        return True
    except OSError:
        return False


def helpers_script():
    """Shell, die die Hilfsskripte nach $R/bin schreibt (Teil des Startskripts auf dem Zielhost)."""
    out = ['mkdir -p "$R/bin"']
    for name, body in HELPERS.items():
        d = _delim(body)
        out.append("cat > \"$R/bin/%s\" <<'%s'\n%s%s\nchmod 755 \"$R/bin/%s\"" % (name, d, body, d, name))
    return "\n".join(out) + "\n"


def write_helpers(run_dir):
    b = Path(run_dir) / "bin"
    b.mkdir(parents=True, exist_ok=True)
    for name, body in HELPERS.items():
        f = b / name
        f.write_text(body, encoding="utf-8", newline="\n")
        try:
            f.chmod(0o755)
        except OSError:
            pass
    return b


def parse_question(text):
    """Frage aus <nr>.question.json. Ungültiges JSON zählt als Frage im Klartext (Nr 0 wird nie beantwortet erwartet)."""
    text = (text or "").strip()
    if not text:
        return None
    try:
        q = json.loads(text)
        if not isinstance(q, dict):
            raise ValueError
    except ValueError:
        return {"id": 1, "question": clean_text(text, 1000), "options": [], "blocking": True, "raw": True}
    try:
        qid = int(q.get("id") or 1)
    except (TypeError, ValueError):
        qid = 1
    opts = [clean_text(str(o), 200).strip() for o in (q.get("options") or []) if str(o).strip()][:8] if isinstance(q.get("options"), list) else []
    return {"id": qid, "question": clean_text(str(q.get("question") or ""), 1000).strip() or "(leere Frage)", "options": opts,
            "blocking": q.get("blocking") is not False, "decision": q.get("decision") is True}


def parse_checks(text):
    out = []
    for line in (text or "").splitlines()[-50:]:
        try:
            c = json.loads(line)
            out.append({"cmd": clean_text(str(c.get("cmd") or ""), 300).strip(), "exit": int(c.get("exit")), "secs": int(c.get("secs") or 0),
                        "ts": int(c.get("ts") or 0)})
        except (ValueError, TypeError, AttributeError):
            continue
    return out


def _delim(*texts):
    n = 0
    while True:
        d = "TINYOPS_EOF_%d" % n
        if not any(d in t for t in texts):
            return d
        n += 1


# ------------------------------------------------------------------ Isolation (Worktree oder Export) als Shell, lokal und remote gleich
def _resolve_base(base):
    b = shlex.quote(base or "")
    return ('BASE=%s; '
            'if [ -n "$BASE" ] && git -C "$REPO" rev-parse -q --verify "$BASE^{commit}" >/dev/null 2>&1; then :; '
            'elif [ -n "$BASE" ] && git -C "$REPO" rev-parse -q --verify "origin/$BASE^{commit}" >/dev/null 2>&1; then BASE="origin/$BASE"; '
            'else BASE=HEAD; fi\n') % b


# Holt höchstens 40 s lang vom Remote und fragt nie nach einem Passwort; dauert es länger, geht es ohne weiter (der Start darf nicht hängen)
_FETCH = ('tfetch() { GIT_TERMINAL_PROMPT=0 git -C "$REPO" fetch -q origin "$1" >/dev/null 2>&1 </dev/null & p=$!; i=0; '
          'while kill -0 $p 2>/dev/null; do [ $i -ge 40 ] && { kill $p 2>/dev/null; break; }; sleep 1; i=$((i+1)); done; wait $p 2>/dev/null; }\n')


def _need_base(need):
    """2026.53.5: Der Stand des Vorgängers muss hier liegen, sonst startet nichts (Exit 50). Fehlt er, holt git ihn einmal vom Remote.
    Mit `ref` (MR): genau dieser Commit wird der Ausgangsstand, wenn er sich holen lässt; sonst holt ihn der Agent wie bisher selbst."""
    if not need:
        return ""
    q = shlex.quote
    if need.get("ref"):
        return _FETCH + ('git -C "$REPO" cat-file -e %(s)s^{commit} 2>/dev/null || tfetch %(r)s\n'
                'git -C "$REPO" cat-file -e %(s)s^{commit} 2>/dev/null && BASE=%(s)s\n') % {"s": q(need["sha"]), "r": q(need["ref"])}
    b = need["branch"]
    return _FETCH + ('NB=%s; NS=%s\n'
            'has() { git -C "$REPO" rev-parse -q --verify "$1^{commit}" >/dev/null 2>&1 && { [ -z "$NS" ] || git -C "$REPO" merge-base --is-ancestor "$NS" "$1" 2>/dev/null; }; }\n'
            'if has "$NB"; then BASE="$NB"; elif has "origin/$NB"; then BASE="origin/$NB"; else\n'
            '  tfetch "+refs/heads/$NB:refs/remotes/origin/$NB"\n'
            '  has "origin/$NB" || exit 50\n  BASE="origin/$NB"\nfi\n') % (q(b), q(need.get("sha") or ""))


def prepare_script(mode, repo_sh, root_sh, rid, branch, base, paths=(), need=None):
    """Setzt WD (Arbeitsordner des Agenten). Exit 41 Ordner fehlt, 43 kein Git, 44 Worktree, 45 Export, 50 Stand des Vorgängers fehlt.
    need: siehe handover.need. Erwartet R und ID."""
    rid = int(rid)
    s = "REPO=%s\n[ -d \"$REPO\" ] || { echo \"Arbeitsverzeichnis fehlt\" >&2; exit 41; }\n" % repo_sh
    if mode == "shared":
        return s + 'WD="$REPO"\n'
    s += 'command -v git >/dev/null 2>&1 || { echo "git fehlt" >&2; exit 43; }\n'
    s += 'git -C "$REPO" rev-parse --git-dir >/dev/null 2>&1 || { echo "kein Git-Repository" >&2; exit 43; }\n'
    s += "WD=%s/.tinyops-wt/%d\n" % (root_sh, rid)
    s += _resolve_base(base) + _need_base(need)
    s += 'mkdir -p "$(dirname "$WD")"\nrm -rf "$WD"\n'
    if mode == "worktree":
        s += ('git -C "$REPO" worktree add -q -b %s "$WD" "$BASE" >&2 || { echo "Worktree konnte nicht angelegt werden" >&2; exit 44; }\n'
              'git -C "$WD" rev-parse HEAD > "$R/$ID.base"\n') % shlex.quote(branch)
        return s
    q = " ".join(shlex.quote(p) for p in paths)
    s += ('mkdir -p "$WD"\n'
          'git -C "$REPO" archive --format=tar "$BASE" -- %s | tar -x -C "$WD" || { echo "Export der freigegebenen Pfade fehlgeschlagen (gibt es sie im Branch?)" >&2; exit 45; }\n'
          'git -C "$REPO" rev-parse "$BASE^{commit}" > "$R/$ID.base"\n'
          '( cd "$WD" && git init -q && git config tinyops.repo "$REPO" && git add -A && git -c user.name=tinyops -c user.email=tinyops@localhost commit -qm "tinyops: freigegebene Pfade" '
          '&& git rev-parse HEAD > "$R/$ID.init" ) >&2 || { echo "Export-Repository konnte nicht angelegt werden" >&2; exit 45; }\n') % q
    return s


def api_prepare_script(root_sh, rid):
    """2026.51.4: Review ohne Repository. Der Stand des MR (tar.gz als Base64) kommt über stdin, nicht im Skript: als Argument von
    `sh -c` oder ssh scheitert er ab etwa 128 kB (Review vom 18.12.). WD ist ein eigener Ordner ohne Git.
    Exit 49, wenn Entpacken fehlschlägt. Erwartet R und ID."""
    rid = int(rid)
    return ('WD=%s/.tinyops-wt/%d-mr\nrm -rf "$WD"; mkdir -p "$WD" || exit 49\n'
            'cat > "$R/$ID.mr.b64" || exit 49\n'
            '{ base64 -d "$R/$ID.mr.b64" 2>/dev/null || base64 -D -i "$R/$ID.mr.b64"; } | tar -xzf - -C "$WD" || '
            '{ rm -f "$R/$ID.mr.b64"; echo "Stand des MR liess sich nicht auspacken" >&2; exit 49; }\n'
            'rm -f "$R/$ID.mr.b64"\n') % (root_sh, rid)


def cleanup_script(mode, repo_sh, wt, rid):
    """Worktree: offene Änderungen als Commit auf dem Agenten-Branch sichern, dann Worktree entfernen (Branch bleibt). Export: Ordner löschen."""
    w = shlex.quote(wt)
    if mode == "worktree":
        return ('REPO=%s; WD=%s; if [ -d "$WD" ]; then cd "$WD" && git add -A && '
                '(git diff --cached --quiet || git -c user.name=tinyops -c user.email=tinyops@localhost commit -qm "tinyops: offener Stand von Lauf %d gesichert" --no-verify); '
                'cd / && git -C "$REPO" worktree remove --force "$WD"; fi; git -C "$REPO" worktree prune; '
                '[ -d "$WD" ] && echo WT-LEFT; true') % (repo_sh, w, int(rid))
    if mode in ("export", "api"):
        return 'rm -rf %s; true' % w
    return "true"


def changes_script(wt):
    """Export: offene Änderungen committen und alle geänderten Dateien seit dem Export auflisten."""
    return ('cd %s && git add -A && (git diff --cached --quiet || git -c user.name=tinyops -c user.email=tinyops@localhost commit -qm "tinyops: Stand des Agenten" --no-verify) >/dev/null '
            '&& INIT=$(cat "$R/$ID.init") && git diff --name-only "$INIT" HEAD && git diff --binary "$INIT" HEAD > "$R/$ID.patch"') % shlex.quote(wt)


def apply_script(repo_sh, root_sh, rid, branch, message):
    """Export: Patch auf einem neuen Branch im echten Repo anwenden (eigener, kurzlebiger Worktree), dann den Worktree entfernen."""
    return ('REPO=%s; AW=%s/.tinyops-wt/%d-apply; BASE=$(cat "$R/$ID.base"); rm -rf "$AW"; '
            'git -C "$REPO" worktree add -q -b %s "$AW" "$BASE" >&2 || exit 44; '
            'if git -C "$AW" apply --index "$R/$ID.patch" >&2 && git -C "$AW" -c user.name=tinyops -c user.email=tinyops@localhost commit -qm %s --no-verify >&2; '
            'then git -C "$REPO" worktree remove --force "$AW"; echo applied; else git -C "$REPO" worktree remove --force "$AW"; git -C "$REPO" branch -D %s >/dev/null 2>&1; exit 46; fi'
            ) % (repo_sh, root_sh, int(rid), shlex.quote(branch), shlex.quote(message), shlex.quote(branch))


ISO_ERR = {41: "Das Arbeitsverzeichnis %s gibt es nicht. Repository dort klonen oder den Ordner beim Projekt/Agenten anpassen.",
           43: "%s ist kein Git-Repository (oder git fehlt). Für die Isolation braucht der Agent ein geklontes Repository.",
           44: "Der Worktree unter %s konnte nicht angelegt werden (Branch schon vorhanden? Repository gesperrt?).",
           45: "Der Export der freigegebenen Pfade aus %s ist fehlgeschlagen. Gibt es die Pfade im Ausgangs-Branch?",
           46: "Die Änderungen liessen sich nicht auf den Ausgangsstand von %s anwenden.",
           47: "Der Arbeitsordner des Laufs unter %s ist nicht mehr da. Weiterführen geht dann nur mit einer neuen Sitzung.",
           48: "Der Arbeitsordner unter %s liess sich nicht auf den neuen Stand des Entwicklers bringen (eigene Änderungen?).",
           49: "Der Stand des MR liess sich unter %s nicht auspacken (base64 oder tar fehlt?).",
           50: "Der Stand des Entwicklers liegt in %s nicht (Branch oder Commit fehlt, auch auf dem Remote). Den Agenten auf demselben Rechner nehmen oder den Branch pushen."}


def resume_prep_script(wd_sh, old_rid, sync=""):
    """0.40: Weiterführen in derselben Sitzung: derselbe Arbeitsordner, Ausgangsstand vom alten Lauf übernehmen.
    sync: Branch, auf den ein Review-Ordner vorgespult wird (der Entwickler hat nachgebessert). Erwartet R und ID."""
    return ("WD=%s\n[ -d \"$WD\" ] || { echo \"Arbeitsordner fehlt\" >&2; exit 47; }\n"
            "for x in base init; do [ -f \"$R/%d.$x\" ] && cp \"$R/%d.$x\" \"$R/$ID.$x\"; done\n"
            "SYNC=%s\nif [ -n \"$SYNC\" ]; then git -C \"$WD\" merge -q --ff-only \"$SYNC\" >&2 || exit 48; git -C \"$WD\" rev-parse HEAD > \"$R/$ID.base\"; fi\n") % (wd_sh, int(old_rid), int(old_rid), shlex.quote(sync or ""))


def remote_start_script(agent, rid, workdir, prompt, prep=None, sess=None):
    cmdline = remote_cmdline(agent, sess)
    d1, d2 = _delim(prompt), _delim(cmdline)
    wd = _sh_path(workdir)
    return """set +e
R="$HOME/.tinyops/runs"
mkdir -p "$R"
chmod 700 "$R" 2>/dev/null || true
rm -f "$R/{rid}.exit" "$R/{rid}.log"
cat > "$R/{rid}.prompt" <<'{d1}'
{prompt}
{d1}
cat > "$R/{rid}.cmd" <<'{d2}'
{cmdline}
{d2}
cat > "$R/runner.sh" <<'TINYOPS_RUNNER_EOF'
{runner}TINYOPS_RUNNER_EOF
command -v tmux >/dev/null 2>&1 || {{ echo "tmux nicht gefunden" >&2; exit 42; }}
rm -f "$R/{rid}.question.json" "$R/{rid}.qn" "$R/{rid}.checks" "$R/{rid}.ak" "$R/{rid}.manual" "$R/{rid}.findings" "$R/{rid}.say" "$R/{rid}.branch" "$R/{rid}.summary.md" "$R/{rid}.answer."*
{helpers}ID={rid}
{prep}echo "$WD" > "$R/{rid}.wd"
tmux new-session -d -s tinyops-{rid} -c "$WD" "sh '$R/runner.sh' {rid}"
echo "started $WD"
""".format(rid=int(rid), d1=d1, d2=d2, prompt=prompt, cmdline=cmdline, runner=RUNNER, helpers=helpers_script(), prep=prep if prep is not None else 'REPO=%s\n[ -d "$REPO" ] || {{ echo "Arbeitsverzeichnis fehlt" >&2; exit 41; }}\nWD="$REPO"\n'.replace("{{", "{").replace("}}", "}") % wd)


def remote_kill_script(rid):
    """Beendet die Sitzung samt Prozessen: erst TERM an die Prozessgruppe jedes Fensters, dann die Sitzung selbst."""
    return ('S=tinyops-%d; for p in $(tmux list-panes -s -t "$S" -F "#{pane_pid}" 2>/dev/null); do '
            'g=$(ps -o pgid= -p "$p" 2>/dev/null | tr -d " "); [ -n "$g" ] && kill -TERM -- "-$g" 2>/dev/null; pkill -TERM -P "$p" 2>/dev/null; done; '
            'sleep 1; tmux kill-session -t "$S" 2>/dev/null; true') % int(rid)


def remote_status_script(ids):
    return ('R="$HOME/.tinyops/runs"; for i in %s; do '
            'if [ -f "$R/$i.exit" ]; then echo "$i exit $(cat "$R/$i.exit")"; '
            'elif tmux has-session -t tinyops-$i 2>/dev/null; then echo "$i running"; '
            'elif [ -f "$R/$i.exit" ]; then echo "$i exit $(cat "$R/$i.exit")"; '
            'else echo "$i gone"; fi; '
            'if [ -f "$R/$i.question.json" ]; then printf "%%s q " "$i"; head -c 4000 "$R/$i.question.json" | tr "\\n\\r" "  "; echo; fi; done') % " ".join(str(int(i)) for i in ids)


def remote_report_script(rid):
    """Bericht, Belege und Ende des Logs eines Laufs auf dem Zielhost. Jeder Abschnitt beginnt mit einer eigenen Zeile @@NAME
    (2026.51.9: davor immer ein Zeilenumbruch, damit ein Marker nie an Text klebt; `parse_report` erkennt nur ganze Zeilen)."""
    i = int(rid)
    return ('R="$HOME/.tinyops/runs"; echo "@@SUMMARY"; head -c 20000 "$R/%d.summary.md" 2>/dev/null; '
            'printf "\\n@@CHECKS\\n"; tail -n 50 "$R/%d.checks" 2>/dev/null; printf "\\n@@AK\\n"; tail -n 200 "$R/%d.ak" 2>/dev/null; '
            'printf "\\n@@MANUAL\\n"; tail -n 30 "$R/%d.manual" 2>/dev/null; printf "\\n@@FINDINGS\\n"; tail -n 100 "$R/%d.findings" 2>/dev/null; '
            'printf "\\n@@SAY\\n"; tail -n 30 "$R/%d.say" 2>/dev/null; printf "\\n@@BRANCH\\n"; tail -n 60 "$R/%d.branch" 2>/dev/null; '   # 2026.51.9
            # 0.40: Kennung der Sitzung (Codex, Vibe nennen sie im Log) und das Ende des Logs für die Antwort im Gespräch
            'printf "\\n@@SESSION\\n"; head -c 400000 "$R/%d.log" 2>/dev/null | grep -a -o -m1 -E %s; printf "\\n@@TAIL\\n"; tail -c 48000 "$R/%d.log" 2>/dev/null; true'
            ) % (i, i, i, i, i, i, i, i, shlex.quote(SESSION_GREP), i)


_REPORT_MARKS = ("checks", "ak", "manual", "findings", "say", "branch", "session", "tail")


def parse_report(out):
    """Ausgabe von remote_report_script in ihre Teile: {summary, checks, ak, manual, findings, say, branch, session, tail}.
    Marker zählen nur als ganze Zeile, in ihrer Reihenfolge; Text in einem Abschnitt (etwa ein Grund mit «@@SESSION») trennt nichts.
    Fehlt ein späterer Marker, bleibt sein Teil leer. None, wenn schon @@CHECKS fehlt. (2026.51.9 aus agents.collect gelöst.)"""
    out = out or ""
    m = re.search(r"(?m)^@@SUMMARY\r?$", out)
    pos, name, parts = (m.end() if m else 0), "summary", {}
    for nxt in _REPORT_MARKS:
        m = re.compile(r"(?m)^@@%s\r?$\n?" % nxt.upper()).search(out, pos)
        if m is None:
            if nxt == "checks":
                return None
            parts[nxt] = ""
            continue
        parts[name], pos, name = out[pos:m.start()], m.end(), nxt
    parts[name] = out[pos:]
    parts["summary"] = parts["summary"].strip("\n")
    return parts


SESSION_GREP = 'session id: *[0-9a-fA-F-]{20,60}|"session_id" *: *"[A-Za-z0-9_.:-]{6,100}"'


def result_script(wt, mode):
    """Was der Lauf am Code geändert hat, gegen den Ausgangsstand: Commits, Dateien, Umfang, offene Änderungen. Nur lesend. Erwartet R und ID."""
    base = "init" if mode == "export" else "base"
    return ('cd %s 2>/dev/null || exit 0; B=$(cat "$R/$ID.%s" 2>/dev/null); [ -n "$B" ] || exit 0; export GIT_OPTIONAL_LOCKS=0; '
            'echo "@@GIT"; git rev-parse -q --verify "$B^{commit}" >/dev/null 2>&1 && git rev-parse -q --verify HEAD >/dev/null 2>&1 && git status --porcelain >/dev/null 2>&1 && echo ja; '
            'echo "@@COMMITS"; git log --format="%%h %%s" "$B..HEAD" 2>/dev/null | head -n 30; '
            'echo "@@STAT"; git diff --shortstat "$B" 2>/dev/null; '
            'echo "@@FILES"; git diff --name-status "$B" 2>/dev/null | head -n 80; '
            'echo "@@DIRTY"; git status --porcelain 2>/dev/null | wc -l; '
            'echo "@@DIFF"; git diff -U0 --no-color "$B" 2>/dev/null | head -c 400000; true') % (shlex.quote(wt), base)


def parse_result(out):
    """Ausgabe von result_script lesen."""
    head, _, diff = (out or "").partition("@@DIFF")      # im Diff beginnen Hunk-Köpfe mit @@: er steht deshalb am Ende und wird vorher abgetrennt
    sec, cur = {"DIFF": diff.splitlines()}, None
    for line in head.splitlines():
        if line.startswith("@@"):
            cur = line[2:].strip()
            sec[cur] = []
        elif cur:
            sec[cur].append(line)
    if "COMMITS" not in sec:
        return None
    commits = [{"sha": x.split(" ", 1)[0], "subject": clean_text(x.split(" ", 1)[1] if " " in x else "", 200).strip()} for x in sec["COMMITS"] if x.strip()]
    files = []
    for x in sec.get("FILES") or []:
        p = x.split("\t")
        if len(p) >= 2:
            files.append({"st": p[0][:1], "path": clean_text(p[-1], 300).strip()})
    stat = " ".join(" ".join(sec.get("STAT") or []).split())
    try:
        dirty = int("".join(sec.get("DIRTY") or ["0"]).strip() or 0)
    except ValueError:
        dirty = 0
    secrets = secretscan.scan_diff("\n".join(sec.get("DIFF") or []), "Ergebnis des Laufs")[:20]
    counts = diff_counts(sec.get("DIFF") or [])
    for f in files:
        f.update(counts.get(f["path"]) or {})
    git = "ja" in [x.strip() for x in sec.get("GIT") or []]      # 2026.53.12: Ausgangsstand, HEAD und Status waren lesbar (Review vom 30.12.)
    return {"commits": commits, "files": files, "stat": clean_text(stat, 200), "dirty": dirty, "secrets": secrets, "git": git}


def answer_script(rid, qid, text):
    d = _delim(text)
    return ('R="$HOME/.tinyops/runs"; [ -d "$R" ] || exit 4\n'
            'cat > "$R/{rid}.answer.{q}.tmp" <<\'{d}\'\n{text}\n{d}\n'
            'mv "$R/{rid}.answer.{q}.tmp" "$R/{rid}.answer.{q}"\n'
            'grep -q \'"id": {q},\' "$R/{rid}.question.json" 2>/dev/null && rm -f "$R/{rid}.question.json"\necho ok\n').format(rid=int(rid), q=int(qid), d=d, text=text)
