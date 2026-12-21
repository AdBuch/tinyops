"""Branch-Karte je Aufgabe und Aufräumen beim Abschluss (2026.51.7, Endspurt A, E27). Fachbereich Agentenläufe und Worktrees.

Die Karte sagt je Aufgabe, was es in git gibt und wo: Repos, Feature-Branch, Agent-Branches, Worktrees mit Ort, Universen, MR.
Sie entsteht aus dem, was tinyops weiss (Läufe, Karte der Aufgabe, Universen), geprüft gegen das, was git an jedem Ort meldet
(Worktree-Scan aus `wtclean`, hier und auf den Agenten-Rechnern). Was nicht stimmt, steht als Warnung am Worktree:
falscher Branch, Ordner fehlt, Commit auf keinem Branch, nicht gepusht, geändert und liegen gelassen, lange unberührt.

Aufräumen beim Abschluss (E27, ersetzt «auf deinen Klick» vom 09.12.): Steht eine Aufgabe auf «Fertig», entfernt tinyops ihre
sauberen Worktrees einmal von selbst. Was weg darf, entscheidet weiter `wtclean.verdict` und am Ort das Skript `wtclean.clean_script`
(nur sauber, Commit auf einem Branch oder Remote, ohne --force). Branches bleiben. Universen räumt dieser Weg nicht auf, weil
dabei die Daten der Umsysteme verloren gehen; die stehen auf der Karte mit «über das Universum entfernen».
Übernehmen vorschlagen (2026.51.9): Ein Agent ruft im Lauf `tinyops-branch übernehmen "Grund"` auf. tinyops sammelt das mit dem Bericht
ein (Spalte `adopt` des Laufs) und zeigt es am Agent-Branch; übernehmen tust du, wie bisher, nur lokal und ohne Push.
Agent-Branch anlegen (2026.52.1): `tinyops-branch anlegen NAME` legt am Ort des Laufs einen weiteren Branch `agent/…` beim aktuellen Commit
an, mit `--wechseln` steht der Lauf danach darauf. tinyops sammelt das ein (Spalte `branches`) und führt den Branch auf der Karte beim Lauf;
ein Worktree auf einem im Lauf angelegten Branch gilt nicht als «falscher Branch».

Hier stehen nur Regeln; Einlesen, Entfernen und Speichern macht `area_workspaces` (Adapter: SSH, git, Datenbank)."""
import fnmatch
import json
import re

import wtclean

STALE_DAYS = 3                 # ab so vielen Tagen ohne Änderung gilt ein Worktree eines fertigen Laufs als liegen gelassen
RETRY_S = 3600                 # ein Ort war nicht erreichbar: frühestens nach einer Stunde noch einmal
MAX_TRIES = 3                  # danach nicht mehr von selbst; die Karte sagt warum
ACTIVE = ("läuft", "zugewiesen")
_BRANCH = re.compile(r"^[A-Za-z0-9._/-]{1,200}$")
_SHA = re.compile(r"^[0-9a-f]{7,64}$")


# ------------------------------------------------------------ Übernehmen vorschlagen (tinyops-branch)
def _int(v, lo, hi):
    """Ganze Zahl in [lo, hi] oder ValueError (auch für 1e999, Text, Bruchzahlen)."""
    if isinstance(v, bool) or not isinstance(v, int) or not lo <= v <= hi:
        raise ValueError(v)
    return v


def _proposal(d):
    """Eine Zeile aus <nr>.branch, nur auf ihre Form geprüft: Branch (leer bei detached HEAD), Commit, Grund, Zahlen. Sonst None.
    Ob sie sich übernehmen lässt, sagt `problems`."""
    if not isinstance(d, dict) or "created" in d:          # 2026.52.1: «angelegt» steht in derselben Datei, ist aber kein Vorschlag
        return None
    br, sha, why = str(d.get("branch") or ""), str(d.get("sha") or "").lower(), " ".join(str(d.get("reason") or "").split())[:1000]
    if (br and (".." in br or not _BRANCH.fullmatch(br))) or not _SHA.fullmatch(sha) or not why:
        return None
    try:          # Review vom 19.12.: 1e999 und ähnliches sind ungültig, statt das Einsammeln abzubrechen
        ahead, dirty, ts = _int(d.get("ahead", -1), -1, 10 ** 6), _int(d.get("dirty", 0), 0, 10 ** 6), _int(d.get("ts", 0), 0, 10 ** 11)
    except ValueError:
        return None
    return {"branch": br, "sha": sha, "ahead": ahead, "dirty": dirty, "reason": why, "ts": ts}


def problems(p):
    """Warum sich ein Vorschlag nicht übernehmen lässt (leer: lässt sich). Fachregel aus E27: nur ein Agent-Branch, nur ein Commit
    ohne offene Änderungen, nur mit Commits über dem Ausgangsstand (unbekannter Ausgangsstand, ahead = -1, zählt nicht dagegen)."""
    out = []
    if not p["branch"].startswith("agent/") or len(p["branch"]) <= len("agent/"):
        out.append("kein Agent-Branch (%s)" % (p["branch"] or "detached HEAD"))
    if p["dirty"]:
        out.append("%d geänderte Dateien, nicht committet" % p["dirty"])
    if p["ahead"] == 0:
        out.append("keine Commits über dem Ausgangsstand")
    return out


def parse_proposal(text):
    """Aus <nr>.branch (JSON je Zeile): der jüngste gültige Vorschlag, sonst None."""
    for line in reversed((text or "").splitlines()):
        try:
            p = _proposal(json.loads(line))
        except ValueError:
            continue
        if p:
            return p
    return None


# ------------------------------------------------------------ Agent-Branch anlegen (tinyops-branch anlegen, 2026.52.1)
# Fachregeln aus E27, an einer Stelle: tinyops-branch (agent_scripts) bekommt sie als ERE und sh-Muster eingesetzt (Review vom 21.12.),
# damit Skript und Einsammeln dasselbe prüfen. git check-ref-format bleibt im Skript als technische Prüfung dazu.
MAX_CREATED = 20
AGENT_BRANCH_ERE = "^agent/[A-Za-z0-9_][A-Za-z0-9._/-]{0,193}$"       # POSIX ERE und Python re zugleich
AGENT_BRANCH_BAD = ("*..*", "*//*", "*/", "*.", "*.lock", "*.lock/*", "*/.*", "*/-*")   # sh-case- und fnmatch-Muster
SWITCH_FROM = "agent/?*"        # wechseln nur von einem Agent-Branch aus, nie von einem Feature-Branch, main oder detached HEAD
_AGENT_BRANCH = re.compile(AGENT_BRANCH_ERE)
_FROM = re.compile(r"[^\x00-\x1f\x7f]{0,200}")      # Herkunft: jeder Name, den git angenommen hat (auch mit +), nur ohne Steuerzeichen


def agent_branch_ok(name):
    """Nur Branches unter agent/, mit einem Namen, den git ohne Umschreiben annimmt."""
    n = name if isinstance(name, str) else ""
    return bool(_AGENT_BRANCH.match(n)) and not n.endswith("\n") and not any(fnmatch.fnmatchcase(n, b) for b in AGENT_BRANCH_BAD)


def may_switch(current):
    """Ob ein Lauf beim Anlegen auf den neuen Branch wechseln darf: nur von seinem Agent-Branch aus (current leer: detached HEAD)."""
    return isinstance(current, str) and "\n" not in current and fnmatch.fnmatchcase(current, SWITCH_FROM)


def sh_case(patterns):
    """sh-case-Muster aus einer Liste (für die Skripte), z. B. «*..*|*//*»."""
    return "|".join(patterns)


def _creation(d):
    """Eine Zeile «angelegt» aus <nr>.branch, auf Form und Fachregel geprüft, sonst None."""
    if not isinstance(d, dict) or "created" not in d:
        return None
    br, sha, frm = str(d.get("created") or ""), str(d.get("sha") or "").lower(), str(d.get("from") or "")
    if not agent_branch_ok(br) or not _SHA.fullmatch(sha) or not _FROM.fullmatch(frm):    # Review vom 21.12.: «from» ist nur Herkunft
        return None
    try:
        sw = d.get("switched", 0)
        switched, ts = _int(int(sw) if isinstance(sw, bool) else sw, 0, 1), _int(d.get("ts", 0), 0, 10 ** 11)   # gespeichert als true/false
    except ValueError:
        return None
    return {"branch": br, "sha": sha, "from": frm, "switched": bool(switched), "reason": " ".join(str(d.get("reason") or "").split())[:300], "ts": ts}


def parse_created(text):
    """Aus <nr>.branch (JSON je Zeile): die im Lauf angelegten Branches in ihrer Reihenfolge, je Name der jüngste Eintrag, höchstens 20."""
    out = {}
    for line in (text or "").splitlines():
        try:
            c = _creation(json.loads(line))
        except ValueError:
            continue
        if c:
            out.pop(c["branch"], None)
            out[c["branch"]] = c
    return list(out.values())[-MAX_CREATED:]


def created_of(run):
    """Im Lauf angelegte Branches aus der Spalte `branches` (nochmals geprüft); [] ohne oder bei kaputtem Inhalt."""
    try:
        raw = json.loads((run or {}).get("branches") or "[]")
    except ValueError:
        return []
    if not isinstance(raw, list):
        return []
    made = (_creation(dict(x, created=x.get("branch"))) if isinstance(x, dict) else None for x in raw)
    return [c for c in made if c][-MAX_CREATED:]


def collected(text):
    """Was aus <nr>.branch in den Lauf geht: {Spalte: JSON}. Leer, wenn nichts Gültiges darin steht (dann bleibt der alte Stand)."""
    out, p, made = {}, parse_proposal(text), parse_created(text)
    if p:
        out["adopt"] = json.dumps(p, ensure_ascii=False)                 # 2026.51.9: der jüngste Vorschlag gilt
    if made:
        out["branches"] = json.dumps(made, ensure_ascii=False)
    return out


def proposal_of(run):
    """Offener Vorschlag eines Laufs für die Ansicht, oder None (keiner, kaputt oder schon übernommen).
    `other` sagt, dass der Agent einen anderen Branch vorschlägt als den, den tinyops für den Lauf kennt; `problems`, was fehlt."""
    if not run or run.get("taken"):
        return None
    try:
        p = _proposal(json.loads(run.get("adopt") or "null"))
    except ValueError:
        return None
    if p:
        p["other"] = bool(run.get("out_branch")) and p["branch"] != run["out_branch"]
        p["created"] = p["branch"] in {c["branch"] for c in created_of(run)}     # 2026.52.1: im Lauf angelegt, kein fremder Branch
        p["problems"] = problems(p)
    return p


def _repo(repos, pid, names):
    key = str(pid) if pid is not None else "?"
    if key not in repos:
        repos[key] = {"project_id": pid, "name": (names or {}).get(pid) or ("Projekt %s" % pid if pid is not None else "ohne Projekt"),
                      "feature": [], "agent_branches": [], "mrs": [], "worktrees": []}
    return repos[key]


def _add(lst, v):
    if v and v not in lst:
        lst.append(v)


def warnings(w, run):
    """Warnungen an einem Worktree. `w` aus dem Scan (exists, branch, sha, dirty, age_s, on_ref, pushed, kind), `run` der Lauf dazu."""
    out = []
    active = bool(run and run.get("status") in ACTIVE)
    if not w.get("exists"):
        return ["Ordner fehlt, nur der Eintrag in git"]
    want = (run or {}).get("out_branch") if (run or {}).get("mode") == "worktree" and w.get("kind") == "agent" else ""
    if want and w.get("branch") and w["branch"] != want and w["branch"] not in {c["branch"] for c in created_of(run) if c["switched"]}:
        out.append("falscher Branch: %s statt %s" % (w["branch"], want))
    elif want and not w.get("branch"):                    # abgelöster HEAD statt des Agent-Branches (Review vom 18.12.)
        out.append("kein Branch ausgecheckt (detached HEAD) statt %s" % want)
    if not w.get("branch") and not w.get("on_ref"):
        out.append("Commit liegt auf keinem Branch")
    if active:
        return out
    if w.get("dirty"):
        out.append("%d geänderte Dateien, nicht committet" % w["dirty"])
    if w.get("pushed") is False and run and run.get("status") == "fertig":
        out.append("nicht gepusht")
    age = w.get("age_s") or 0
    if age >= STALE_DAYS * 86400:
        out.append("seit %d Tagen unberührt" % (age // 86400))
    return out


def build(task, card, runs, locations, universes, names=None, cleanup=None):
    """Branch-Karte einer Aufgabe.
    card: Karte der Aufgabe (`items` mit MRs und Branches) oder None; runs: Läufe der Aufgabe (wie im Store);
    locations: `App.worktrees()["locations"]`; universes: `store.uni_all()`; names: {project_id: Name}; cleanup: Stand des Aufräumens."""
    repos, by_id = {}, {r["id"]: r for r in runs or []}
    busy = wtclean.busy_of(runs)
    for r in sorted(runs or [], key=lambda r: r["id"]):
        if r.get("phase") == "review" and r.get("mr"):
            continue                                       # Reviews fremder MRs hängen am MR, nicht an Branches dieser Aufgabe
        rp = _repo(repos, r.get("project_id"), names)
        _add(rp["feature"], r.get("branch"))
        if r.get("out_branch"):
            rp["agent_branches"].append({"branch": r["out_branch"], "run": r["id"], "status": r.get("status") or "",
                                         "taken": bool(r.get("taken")), "agent": r.get("agent") or "", "proposed": proposal_of(r)})
        for c in created_of(r):                            # 2026.52.1: im Lauf mit tinyops-branch anlegen
            if c["branch"] != r.get("out_branch"):
                rp["agent_branches"].append({"branch": c["branch"], "run": r["id"], "status": r.get("status") or "", "taken": False,
                                             "agent": r.get("agent") or "", "proposed": None, "created": c})
    for it in (card or {}).get("items") or []:
        if it.get("project_id") is None:
            continue
        rp = _repo(repos, it["project_id"], names)
        _add(rp["feature"], it.get("branch"))
        if it.get("iid"):
            rp["mrs"].append({"iid": it["iid"], "url": it.get("url") or "", "branch": it.get("branch") or "", "title": it.get("title") or "",
                              "draft": bool(it.get("draft"))})
    errors, total, warned = [], 0, 0
    for loc in locations or []:
        if loc.get("error"):
            errors.append({"where": loc.get("name") or loc.get("id"), "error": loc["error"]})
        for w in loc.get("items") or []:
            run = by_id.get(w.get("run"))
            if w.get("ticket") != task and not run:
                continue
            if w.get("kind") == "universe":
                continue                                   # steht beim Universum
            if wtclean.in_use(w, busy):                     # Fortsetzung im Ordner des Vorgängers: zählt als laufend
                run = dict(run or {}, status="läuft")
            ws = warnings(w, run)
            rp = _repo(repos, (run or {}).get("project_id"), names)
            rp["worktrees"].append({"where": loc.get("name") or "", "loc": loc.get("id") or "", "path": w["path"], "branch": w.get("branch") or "",
                                    "sha": w.get("sha") or "", "kind": w.get("kind") or "", "run": w.get("run"), "dirty": w.get("dirty") or 0,
                                    "pushed": w.get("pushed"), "warnings": ws, "can": bool(w.get("can")), "why": w.get("why") or ""})
            total += 1
            warned += bool(ws)
    unis = [{"name": u["name"], "path": u.get("path") or "", "repos": u.get("repos") or {}, "up": bool(u.get("up"))}
            for u in universes or [] if u.get("key") == task]
    for rp in repos.values():
        rp["worktrees"].sort(key=lambda w: (not w["warnings"], w["where"], w["path"]))
    out = [rp for rp in repos.values() if rp["feature"] or rp["agent_branches"] or rp["mrs"] or rp["worktrees"]]
    out.sort(key=lambda rp: (rp["project_id"] is None, rp["name"]))
    return {"task": task, "repos": out, "universes": unis, "errors": errors, "worktrees": total, "warnings": warned,
            "ok": not warned and not errors, "cleanup": cleanup or None}


# ------------------------------------------------------------ Aufräumen beim Abschluss
def cleanup_due(cards, state, now):
    """Aufgaben, deren saubere Worktrees jetzt von selbst weg sollen: die Karte steht auf «Fertig» (nicht bloss: tinyops kennt sie
    nicht mehr; nach einem fehlgeschlagenen Abgleich wäre sonst alles «abgeschlossen»), noch nicht erledigt, höchstens MAX_TRIES
    Versuche, nach einem Fehler frühestens nach RETRY_S."""
    due = []
    for key, c in (cards or {}).items():
        if (c or {}).get("stage") != "done":
            continue
        s = (state or {}).get(key) or {}
        if s.get("done") or s.get("tries", 0) >= MAX_TRIES or (s.get("ts") and now - s["ts"] < RETRY_S):
            continue
        due.append(key)
    return sorted(due)


def reopened(cards, state):
    """Stand für Aufgaben vergessen, die nicht mehr auf «Fertig» stehen (wieder geöffnet): beim nächsten Abschluss neu aufräumen.
    Aufgaben, die tinyops gar nicht mehr kennt, bleiben im Stand, damit nichts zweimal läuft."""
    return {k: v for k, v in (state or {}).items() if k not in (cards or {}) or (cards[k] or {}).get("stage") == "done"}


def record(state, key, removed, kept, errors, now):
    """Ergebnis eines Versuchs. Erledigt, wenn jeder Ort erreichbar war; Geändertes, das bleibt, gilt als erledigt (es bleibt mit Grund)."""
    s = dict((state or {}).get(key) or {})
    s.update(ts=now, tries=s.get("tries", 0) + 1, removed=s.get("removed", 0) + removed, kept=kept[:20], errors=errors[:5], done=not errors)
    return dict(state or {}, **{key: s})
