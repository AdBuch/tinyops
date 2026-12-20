"""Universum zieht nach (2026.51.11, Endspurt A, E27; Wunsch vom 11.12.: das Universum der aktiven Aufgabe zieht nach jedem
Entwickeln-Lauf nach). Fachbereich Universen.

Ein Universum zeigt ein Repo aus einem Lauf, wenn du im Dialog «Lauf» als Quelle gewählt hast: tinyops hat dafür den Branch des
Laufs in einen Worktree neben deinem Checkout geholt (`<repo>-run<Nr>`). Endet danach ein weiterer Entwickeln-Lauf derselben Aufgabe
im selben Repo mit «fertig», holt tinyops dessen Stand in genau diesen Worktree. IntelliJ und die Run-Configs des Universums
zeigen so ohne Klick den neuesten entwickelten Stand; Ports, Ordner und Umsysteme bleiben, wie sie sind.

Sicher heisst hier: nur Repos, die aus einem Lauf kommen (dein Checkout, ein Branch oder ein MR bleiben unberührt); nur ein Worktree,
der zu deinem Checkout dieses Repos gehört; nur wenn er keine geänderten Dateien hat (dann bleibt er mit Grund stehen); nur
`checkout --detach` auf den Commit des Laufs, kein Branch wird verschoben, nichts gepusht. Schlägt es fehl, versucht es tinyops
nach einer Stunde noch einmal, höchstens dreimal; der Grund steht am Universum.

Hier stehen nur Regeln. Holen und Auschecken macht `area_universe` (Adapter: git, Datenbank), angestossen vom Wächter."""
import json
import re

KV = "nachziehen"
RETRY_S = 3600
MAX_TRIES = 3
_LAUF = re.compile(r"^Lauf (\d{1,9})$")


def load(raw):
    try:
        d = json.loads(raw or "{}")
    except ValueError:
        return {}
    return d if isinstance(d, dict) else {}


def run_repos(u):
    """{Repo: Lauf-Nr} der Repos eines Universums, die aus einem Lauf kommen und einen eigenen Worktree haben.
    Neue Universen merken sich die Nummer (`runs`); ältere nur in der Beschriftung «Lauf N»."""
    swap, picks, runs, labels = u.get("swap") or {}, u.get("picks") or {}, u.get("runs") or {}, u.get("repos") or {}
    out = {}
    for rn, path in swap.items():
        if (picks.get(rn) or {}).get("kind") != "run" or not path:
            continue
        nr = runs.get(rn)
        if not isinstance(nr, int) or isinstance(nr, bool):
            m = _LAUF.match(str(labels.get(rn) or ""))
            nr = int(m.group(1)) if m else None
        if nr:
            out[rn] = nr
    return out


def _develop_done(r):
    return (r.get("phase") or "develop") == "develop" and r.get("status") == "fertig"


def due(universes, runs_of, repo_of, state, now):
    """Was jetzt nachzuziehen ist: [{universe, repo, path, from, run}]. runs_of(ticket) -> Läufe der Aufgabe (Zeilen aus der Datenbank),
    repo_of(run) -> Name des Repos eines Laufs ("" wenn unbekannt), state: Stand aus `record`. Je Universum und Repo nur der jüngste
    fertige Entwickeln-Lauf derselben Aufgabe, der neuer ist als der gezeigte; ein Versuch für denselben Lauf erst nach RETRY_S und
    höchstens MAX_TRIES mal. Läuft gerade ein Entwickeln-Lauf in diesem Repo, wartet es, bis er fertig ist."""
    out = []
    for u in universes or []:
        key = u.get("key") or ""
        rr = run_repos(u)
        if not key or not rr:
            continue
        runs = runs_of(key) or []
        for rn, cur in sorted(rr.items()):
            mine = [r for r in runs if (r.get("phase") or "develop") == "develop" and int(r.get("id") or 0) > cur and repo_of(r) == rn]
            if any(r.get("status") in ("zugewiesen", "läuft") for r in mine):
                continue
            done = [r for r in mine if _develop_done(r)]
            if not done:
                continue
            new = max(done, key=lambda r: int(r["id"]))
            st = ((state.get(u["name"]) or {}).get(rn)) or {}
            if st.get("run") == new["id"]:
                if st.get("done") or int(st.get("tries") or 0) >= MAX_TRIES or now - float(st.get("ts") or 0) < RETRY_S:
                    continue
            out.append({"universe": u["name"], "repo": rn, "path": u["swap"][rn], "from": cur, "run": int(new["id"])})
    return out


def record(state, item, result, now):
    """Ergebnis eines Versuchs festhalten. result: {state: nachgezogen|aktuell|bleibt|fehler, sha, why}. «bleibt» (geänderter
    Worktree, fremder Ordner) gilt als erledigt: ein neuer Versuch käme zum selben Schluss, erst der nächste Lauf versucht es wieder."""
    s = dict(state)
    per = dict(s.get(item["universe"]) or {})
    old = per.get(item["repo"]) or {}
    tries = int(old.get("tries") or 0) + 1 if old.get("run") == item["run"] else 1
    ok = result.get("state") in ("nachgezogen", "aktuell")
    per[item["repo"]] = {"run": item["run"], "from": item["from"], "state": result.get("state") or "fehler", "sha": str(result.get("sha") or "")[:64],
                         "why": str(result.get("why") or "")[:300], "ts": now, "tries": tries, "done": ok or result.get("state") == "bleibt"}
    s[item["universe"]] = per
    return s


def apply(u, item, result):
    """Daten des Universums nach einem Versuch: zieht es nach, zeigt das Repo jetzt «Lauf <neu>». Gibt None zurück, wenn sich
    nichts ändert (dann wird nichts gespeichert)."""
    if result.get("state") not in ("nachgezogen", "aktuell"):
        return None
    d = {k: v for k, v in u.items() if k not in ("name", "created")}
    d["runs"] = dict(d.get("runs") or {}, **{item["repo"]: item["run"]})
    d["repos"] = dict(d.get("repos") or {}, **{item["repo"]: "Lauf %d" % item["run"]})
    return d


def view(state, name):
    """Für die Karte des Universums: je Repo der letzte Versuch, kurz."""
    out = []
    for rn, st in sorted(((state or {}).get(name) or {}).items()):
        if not isinstance(st, dict):
            continue
        out.append({"repo": rn, "run": st.get("run"), "from": st.get("from"), "state": st.get("state") or "", "sha": st.get("sha") or "",
                    "why": st.get("why") or "", "ts": st.get("ts") or 0, "tries": st.get("tries") or 0,
                    "gave_up": not st.get("done") and int(st.get("tries") or 0) >= MAX_TRIES})
    return out


def forget(state, names):
    """Stand von Universen, die es nicht mehr gibt, entfernen."""
    return {k: v for k, v in (state or {}).items() if k in set(names)}
