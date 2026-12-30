"""Ablauf je Aufgabe in der Weiche (2026.51.3, Wunsch vom 16.12.: «momentan sprechen sie nicht einfach miteinander, ein Workflow wäre
nicht schlecht … die Resultate werden nicht wirklich übergeben»).

Fachbereich Agentenläufe. Ist der Ablauf einer Aufgabe eingeschaltet, reicht tinyops das Ergebnis eines fertigen Laufs an die nächste
besetzte Rolle weiter:

    Plan ─(du gibst frei)─▶ Entwickeln ─▶ Review ─(Befunde)─▶ zurück ans Entwickeln ─▶ derselbe Reviewer prüft erneut
                                              └─(keine)─▶ Test ─(Kriterien nicht bestätigt)─▶ zurück ans Entwickeln ─▶ Test erneut
                                                               └─(alle bestätigt)─▶ du nimmst ab

Ohne dich geht es nicht weiter: bei der Plan-Freigabe, bei einer Rückfrage (der Lauf arbeitet dann noch), wenn ein Lauf nicht «fertig»
endet, nach höchstens `rounds` Runden zurück ans Entwickeln und bei der Abnahme. Den ersten Lauf startest du im Dialog (Projekt, Branch,
Auftrag); danach kommen Projekt und Branch aus den Läufen.

Hier stehen Regeln und Ablauf. Gespeichert wird über `kv_get`/`kv_set` (Schlüssel `ablauf`), gestartet, zurückgegeben und erneut
geprüft über hineingereichte Funktionen, damit sich alles ohne App, SSH und Agenten prüfen lässt.

2026.53.5: Prüfen mehrere Reviewer («alle prüfen»), startet der Ablauf sie auf demselben Stand, wartet auf alle und gibt ihre Befunde
gemeinsam zurück. Weiter geht nur, was committet ist (handover.py). Review-Aufgaben (fremde MRs) laufen getrennt davon: sie gehen
nie ans Entwickeln, und Reviews eines MR zählen nie als Schritt einer eigenen Aufgabe.
"""
import json
import threading
import time

import coordinator
import crew as crew_rules
import handover
import reviewteam
import talk
from common import UserError

KEY = "ablauf"
ROUNDS = 2                       # Standard: so oft zurück ans Entwickeln, dann fragt der Ablauf dich
LABEL = {coordinator.PHASE: coordinator.LABEL, "plan": "Plan", "develop": "Entwickeln", "review": "Review", "test": "Test"}
KEEP = 300
_LOCK = threading.Lock()         # Wächter und Klicks dürfen nicht gleichzeitig denselben Schritt auslösen


# -- Speicher
def load(store):
    try:
        d = json.loads(store.kv_get(KEY) or "{}")
    except ValueError:
        return {}
    return d if isinstance(d, dict) else {}


def _save(store, all_):
    store.kv_set(KEY, json.dumps(dict(list(all_.items())[-KEEP:]), ensure_ascii=False))


def _note(st, text):
    st.setdefault("log", []).append({"ts": int(time.time()), "text": text[:400]})
    st["log"] = st["log"][-20:]


def set_on(store, body, audit):
    """Ablauf einer Aufgabe ein- oder ausschalten, Runden setzen, nach einem Halt wieder freigeben. body: task, on, key, title, url,
    rounds, retry. Gibt den neuen Stand aller Aufgaben zurück."""
    b = body or {}
    task = str(b.get("task") or "").strip()
    if not task or len(task) > 120:
        raise UserError("Welche Aufgabe? Die Kennung fehlt.")
    all_ = load(store)
    st = dict(all_.pop(task, {}))
    if "on" in b:
        st["on"] = bool(b["on"])
        _note(st, "Ablauf eingeschaltet" if st["on"] else "Ablauf ausgeschaltet")
    for k in ("key", "title", "url"):
        if b.get(k) not in (None, ""):
            st[k] = str(b[k])[:300]
    if "api" in b:                                   # 2026.51.4: Review nur über die API (None: tinyops entscheidet)
        st["api"] = None if b["api"] in (None, "") else bool(b["api"])
    if b.get("kind") == "review":                    # 2026.51.4: Review eines fremden MR
        try:
            st.update(kind="review", project_id=int(b["project_id"]), iid=int(b["iid"]))
        except (KeyError, TypeError, ValueError):
            raise UserError("Für ein Review braucht der Ablauf Projekt und MR-Nummer.")
    if b.get("rounds") not in (None, ""):
        try:
            st["rounds"] = max(0, min(5, int(b["rounds"])))
        except (TypeError, ValueError):
            raise UserError("Runden: eine Zahl von 0 bis 5.")
    if b.get("retry"):                   # nach einem Halt: den letzten Lauf noch einmal ansehen
        if st.get("stop"):               # 2026.53.5: Reviewer, die bis hier nicht fertig wurden, starten neu
            st["redo"] = int(st.get("acted") or 0)
        st.pop("acted", None), st.pop("stop", None)
        if b.get("reset"):
            st["rounds_used"] = 0
        _note(st, "Weiter nach Halt")
    all_[task] = st
    _save(store, all_)
    audit("ablauf.set", task, on=st.get("on", False), rounds=st.get("rounds", ROUNDS))
    return {"ablauf": all_}


# -- Regeln
EARLY = (coordinator.PHASE, "plan")              # vor dem Entwickeln
RECOLLECT = ("develop", coordinator.PHASE)      # nach «Weiter» liest tinyops ihren Worktree neu: vielleicht hast du inzwischen committet oder verworfen


def recollect(rows):
    """Der jüngste Entwickeln-Lauf und je Arbeitsordner der jüngste Lauf des Koordinators (fertig, mit Worktree): diese liest «Weiter» neu ein."""
    out = {}
    for r in rows:
        ph = r.get("phase") or "develop"
        k = (RECOLLECT.index(ph), coordinator.place(r) if ph == coordinator.PHASE else "") if ph in RECOLLECT else None
        if k and (k not in out or r["id"] > out[k]["id"]):
            out[k] = r
    return [out[k] for k in sorted(out)]


def norm(v):
    """Was der Ablauf von einem Lauf braucht (aus run_view)."""
    crit = v.get("criteria") or []
    return {"id": v["id"], "agent": v.get("agent"), "phase": v.get("phase") or "develop", "status": v.get("status"), "active": bool(v.get("active")),
            "mode": v.get("mode") or "", "dirty": int((v.get("result") or {}).get("dirty") or 0), "commits": len((v.get("result") or {}).get("commits") or []), "files": len((v.get("result") or {}).get("files") or []),
            "git": (v.get("result") or {}).get("git") is True, "resumes": bool(v.get("same_session")), "wt": v.get("wt") or "",
            "aside": talk.aside(v), "gate": v.get("gate") or "", "parent": str(v.get("parent") or ""),
            "findings": sum(1 for f in (v.get("findings") or []) if f.get("severity") in ("hoch", "mittel")),
            "open": [c for c in crit if c.get("state") in ("open", "unclear")], "sha": ((v.get("mr") or {}).get("sha") or "")}


def _step(do, why, **kw):
    return dict(kw, do=do, why=why)


def _team_wait(t):
    n = len(t["done"]) + len(t["active"]) + len(t["later"]) + len(t["failed"])
    if t["active"]:
        return _step("wait", "%d von %d Reviewern fertig." % (len(t["done"]), n), who="agent")
    if t["later"]:
        return _step("wait", "%d von %d Reviewern fertig. Es wartet: %s (arbeitet gerade an etwas anderem)." % (len(t["done"]), n, ", ".join(t["later"])), who="agent")
    return None


def _team_failed(t):
    bad = t["failed"]
    return _step("stop", "%s. Sieh nach; «Weiter» startet %s neu. Oder nimm den Reviewer aus der Rolle." % (
        "; ".join("Lauf %d endete mit «%s»" % (r["id"], r["status"]) for r in bad), "ihn" if len(bad) == 1 else "sie"), who="du", run=max(r["id"] for r in bad))


def _team(roles, runs, st, busy):
    """Stand der Reviewer, wenn alle prüfen sollen und gerade das Review dran ist: (Entwickeln-Lauf, reviewteam.stand), sonst None."""
    want, dev = crew_rules.panel(roles), next((r for r in reversed(runs) if r["phase"] == "develop"), None)
    if not want or not dev or dev["status"] != "fertig" or st.get("from") == "test":
        return None
    after = [r for r in runs if r["id"] > dev["id"]]
    if any(r["phase"] != "review" for r in after):
        return None
    return dev, reviewteam.stand(want, after, busy, st.get("redo"))


def _not_committed(dev, st, used, most):
    """Der Entwickler hat etwas nicht committet: einmal zurück damit, statt einen unvollständigen Stand prüfen zu lassen."""
    why = handover.unready(dev)
    if not why:
        return None
    if used >= most or not dev.get("resumes"):       # ohne seine Sitzung finge er in einem neuen Worktree an, ohne das Offene (Review vom 29.12.)
        return _step("stop", "Lauf %d: %s. Reviewer und Tester sähen es nicht. Committe es selbst%s, dann «Weiter»." % (
            dev["id"], why, " in %s" % dev["wt"] if dev.get("wt") else ""), who="du", run=dev["id"])
    return _step("back", "%s: zurück ans Entwickeln zum Committen (Runde %d von %d)." % (why, used + 1, most), run=dev["id"], same=True,
                 src=st.get("from") or "commit", note=handover.COMMIT_NOTE, after=dev["id"])


def decide(roles, runs, st, busy=()):
    """Nächster Schritt für eine Aufgabe. roles: Besetzung (Rolle → Agenten), runs: norm() aller Läufe der Aufgabe, st: Stand des Ablaufs,
    busy: Agenten, die gerade arbeiten. do: start (role, parent), reviewers (agents, parent), back (run oder runs, note), again (run = Entwickeln-Lauf), gate (du gibst den Plan frei), wait, stop, done."""
    roles = roles or {}
    runs = coordinator.steering(sorted(runs, key=lambda r: r["id"]))      # 2026.53.12: nach der Übergabe steuert der Koordinator nichts mehr
    if not runs:
        first = "den Koordinator" if roles.get(coordinator.PHASE) else "den ersten Schritt"      # 2026.53.12 (E27)
        return _step("wait", "Starte %s im Dialog; danach reicht der Ablauf weiter." % first, who="du")
    while (back := runs[-1]).get("aside") and back["phase"] == "plan" and not back["active"] and any(r["phase"] not in EARLY for r in runs[:-1]):
        runs = runs[:-1]                             # 2026.53.12: ein Gespräch mit dem Planer wirft die Aufgabe nicht zurück (Koordinator: steering)
    last, used, most = runs[-1], int(st.get("rounds_used") or 0), int(st.get("rounds", ROUNDS))
    team = _team(roles, runs, st, busy)
    if team and team[1]["start"] and not st.get("stop"):
        dev, t = team
        return _not_committed(dev, st, used, most) or _step("reviewers", "Entwickelt: %d Reviewer prüfen den Stand aus Lauf %d." % (len(t["start"]), dev["id"]),
                                                            agents=t["start"], role="review", parent=dev["id"], after=last["id"])
    if any(r["active"] for r in runs):
        return (team and _team_wait(team[1])) or _step("wait", "Ein Agent arbeitet.", who="agent")      # auch einer, der nicht mehr besetzt ist
    if st.get("acted") and int(st["acted"]) >= last["id"]:
        return _step("stop", st["stop"], who="du", run=last["id"]) if st.get("stop") else _step("wait", "Erledigt bis Lauf %d." % last["id"], who="du")
    if team:
        dev, t = team
        if t["failed"]:
            return _team_failed(t)
        if t["later"]:
            return _team_wait(t)
        n = sum(r["findings"] for r in t["done"])
        if n and used >= most:
            return _step("stop", "Nach %d %s noch %d Befunde von %d Reviewern: du entscheidest." % (used, "Runde" if used == 1 else "Runden", n, len(t["done"])), who="du", run=last["id"])
        if n:
            return _step("back", "%d Befunde von %d Reviewern gemeinsam zurück ans Entwickeln (Runde %d von %d)." % (n, len(t["done"]), used + 1, most),
                         run=last["id"], runs=[r["id"] for r in t["done"]], src="review", after=last["id"])
        if roles.get("test"):
            return _step("start", "Alle %d Reviewer ohne Befunde: Test des Stands aus Lauf %d." % (len(t["done"]), dev["id"]), role="test", parent=dev["id"], after=last["id"])
        return _step("done", "Alle %d Reviewer ohne wichtige Befunde. Du nimmst ab." % len(t["done"]), who="du", after=last["id"])
    ph = last["phase"]
    if last["status"] != "fertig":
        return _step("stop", "Lauf %d (%s) endete mit «%s». Sieh ihn dir an, dann «Weiter»." % (last["id"], LABEL[ph], last["status"]), who="du", run=last["id"])
    dev = next((r for r in reversed(runs) if r["phase"] == "develop" and r["status"] == "fertig"), None)
    if ph == coordinator.PHASE:                      # 2026.53.12 (E27): eingerichtet, dann der erste Arbeitsschritt
        return coordinator.decide(roles, last, _step)
    if ph == "plan":
        if not roles.get("develop"):
            return _step("stop", "Plan fertig, aber kein Entwickler besetzt.", who="du", run=last["id"])
        ok = [r for r in runs if r["phase"] == "plan" and r["gate"] == "ok" and r["status"] == "fertig"]
        if not ok:
            return _step("gate", "Plan freigeben: dann entwickelt %s mit diesem Plan." % "der Entwickler", who="du", run=last["id"])
        return _step("start", "Plan freigegeben: Entwickeln mit dem Plan aus Lauf %d." % ok[-1]["id"], role="develop", parent=ok[-1]["id"], after=last["id"])
    if ph == "develop":
        if (roles.get("review") or roles.get("test")) and (s := _not_committed(last, st, used, most)):
            return s
        came = st.get("from")
        if came == "review" and roles.get("review"):
            return _step("again", "Nachgebessert: der Reviewer prüft erneut.", run=last["id"], after=last["id"])
        if came == "test" and roles.get("test"):
            return _step("start", "Nachgebessert: der Tester prüft erneut.", role="test", parent=last["id"], after=last["id"])
        if roles.get("review"):
            return _step("start", "Entwickelt: Review mit Bericht, Commits und Kriterien aus Lauf %d." % last["id"], role="review", parent=last["id"], after=last["id"])
        if roles.get("test"):
            return _step("start", "Entwickelt: Test mit Bericht und Kriterien aus Lauf %d." % last["id"], role="test", parent=last["id"], after=last["id"])
        return _step("done", "Entwickelt. Kein Reviewer und kein Tester besetzt: du nimmst ab.", who="du", after=last["id"])
    if ph == "review":
        if last["findings"]:
            if used >= most:
                return _step("stop", "Nach %d %s noch %d Befunde: du entscheidest." % (used, "Runde" if used == 1 else "Runden", last["findings"]), who="du", run=last["id"])
            return _step("back", "%d Befunde zurück ans Entwickeln (Runde %d von %d)." % (last["findings"], used + 1, most), run=last["id"], src="review", after=last["id"])
        if roles.get("test") and dev:
            return _step("start", "Review ohne Befunde: Test des Stands aus Lauf %d." % dev["id"], role="test", parent=dev["id"], after=last["id"])
        return _step("done", "Review ohne wichtige Befunde. Du nimmst ab.", who="du", after=last["id"])
    if ph == "test":
        if last["open"]:
            if used >= most:
                return _step("stop", "Nach %d %s bestätigt der Tester %d Kriterien nicht: du entscheidest." % (used, "Runde" if used == 1 else "Runden", len(last["open"])), who="du", run=last["id"])
            note = "Der Tester bestätigt diese Kriterien nicht:\n" + "\n".join(
                "- AK%s: %s%s" % (c.get("n"), c.get("text", "")[:200], (" (" + c["note"][:300] + ")") if c.get("note") else "") for c in last["open"][:20])
            return _step("back", "%d Kriterien nicht bestätigt: zurück ans Entwickeln (Runde %d von %d)." % (len(last["open"]), used + 1, most), run=last["id"], src="test", note=note, after=last["id"])
        return _step("done", "Test bestätigt alle Kriterien. Du nimmst ab.", who="du", after=last["id"])
    return _step("stop", "Unbekannte Phase.", who="du", run=last["id"])


_same_sha = reviewteam.same_sha


WITH_AUTHOR = ("requested_changes", "reviewed", "approved")    # dein Review ist abgegeben: der MR liegt beim Autor


def review_now(mr):
    """Stand eines MR für die Review-Aufgabe, aus dem Ausschnitt des letzten Abgleichs (sha, draft, my_review). None heisst: der MR
    ist nicht mehr in deinen Listen (gemergt, geschlossen, nicht mehr zugewiesen); dann startet nichts (Review vom 18.12.)."""
    if not mr:
        return {"sha": "", "waiting": True, "gone": True}
    return {"sha": mr.get("sha") or "", "waiting": bool(mr.get("draft")) or (mr.get("my_review") or "") in WITH_AUTHOR}


def decide_review(roles, runs, st, now, busy=()):
    """Review-Aufgabe (fremder MR, 2026.51.4): die Vorprüfung startet von selbst auf dem aktuellen Stand des MR; schiebt der Autor
    nach, gibt es eine neue. Danach bist du dran: Befunde sichten, entscheiden. Liegt der MR beim Autor, wartet der Ablauf.
    now: {"sha": aktueller Stand, "waiting": liegt beim Autor}. runs: norm() der Review-Läufe zu diesem MR (mit "sha")."""
    if not (roles or {}).get("review"):
        return _step("wait", "Reviewer besetzen, dann prüft er von selbst vor.", who="du")
    runs = sorted(runs, key=lambda r: r["id"])
    want = crew_rules.panel(roles)
    if not want and any(r["active"] for r in runs):
        return _step("wait", "Der Reviewer prüft vor.", who="agent")
    if (now or {}).get("gone"):
        return _step("wait", "Der MR ist nicht mehr in deinen Listen (gemergt, geschlossen oder nicht mehr zugewiesen).", who="other")
    if (now or {}).get("waiting"):
        return _step("wait", "Der MR liegt beim Autor. Schiebt er nach, prüft der Reviewer den neuen Stand.", who="other")
    sha = (now or {}).get("sha") or ""
    mine = [r for r in runs if _same_sha(r.get("sha") or "", sha)]
    if want:                                         # 2026.53.5: alle prüfen denselben Stand; laufende zählen mit, auch wenn die Liste hinterherhinkt
        t = reviewteam.stand(want, mine + [r for r in runs if r["active"] and r not in mine], busy, st.get("redo"))
        if t["start"] and not st.get("stop"):
            return _step("reviewers", "%d Reviewer prüfen den Stand %s vor." % (len(t["start"]), sha[:8]), agents=t["start"], role="review", after=runs[-1]["id"] if runs else 0)
        if s := _team_wait(t):
            return s
        return _team_failed(t) if t["failed"] else _step(
            "wait", "Alle %d Vorprüfungen fertig: Befunde sichten, als Entwürfe anlegen, in GitLab entscheiden." % len(t["done"]), who="du", run=runs[-1]["id"] if runs else 0)
    if not mine:
        return _step("start", ("Neuer Stand %s: der Reviewer prüft erneut vor." if runs else "Der Reviewer prüft den Stand %s vor.") % sha[:8],
                     role="review", after=runs[-1]["id"] if runs else 0)
    last = mine[-1]
    if last["status"] != "fertig":
        return _step("stop", "Vorprüfung (Lauf %d) endete mit «%s». Sieh sie dir an, dann «Weiter»." % (last["id"], last["status"]), who="du", run=last["id"])
    return _step("wait", "Vorprüfung fertig (Lauf %d): Befunde sichten, als Entwürfe anlegen, in GitLab entscheiden." % last["id"], who="du", run=last["id"])


# -- Ablauf
def tick(store, crew, runs_of, ops, audit, only=None, now_of=None, busy_of=None, talks=None):
    """Für jede Aufgabe mit eingeschaltetem Ablauf den nächsten Schritt ausführen. runs_of(task) -> [norm], ops: start(task, st, role,
    parent) -> neuer Lauf, back(run, note) -> neuer Lauf, again(run) -> neuer Lauf oder None (dann neues Review),
    reviewers(task, st, parent, agents) -> neue Läufe, back_all(runs) -> neuer Lauf,
    commit(run, note) -> neuer Lauf in derselben Sitzung und demselben Worktree, sonst UserError. busy_of() -> Agenten, die gerade arbeiten. talks:
    talk.Desk, was die Agenten zuerst untereinander klären (2026.53.11). Gibt die ausgeführten Schritte zurück. Ein Fehler hält nur diese Aufgabe an (Grund im Stand), nie die anderen."""
    if not _LOCK.acquire(blocking=False):
        return []
    try:
        all_, did = load(store), []
        for task, st in list(all_.items()):
            if not st.get("on") or (only and task != only) or st.get("stop"):     # angehalten: erst «Weiter»
                continue
            try:
                s = _decide(task, st, crew, runs_of, now_of, busy_of, talks)
            except UserError as e:                   # Review vom 18.12.: ein Fehler beim Entscheiden hält nur diese Aufgabe an
                s = _step("stop", "Angehalten: %s" % str(e)[:300], who="du")
            if s["do"] not in ("start", "reviewers", "back", "again", "done", "stop", "talk") or (s["do"] == "stop" and st.get("stop") == s["why"]):
                continue
            if s["do"] != "talk":                    # ein Gespräch ist kein Schritt: der letzte Lauf bleibt dran
                st["acted"] = s.get("after") or s.get("run")
            try:
                if s["do"] == "talk":
                    new = talks.do(task, s)
                    if s.get("from") in ("review", "test") and s.get("to") == "develop":
                        st["from"] = s["from"]       # ändert der Entwickler dabei etwas, prüft dieselbe Rolle erneut
                elif s["do"] == "reviewers":
                    new = ops["reviewers"](task, st, s.get("parent"), s["agents"])
                    st.pop("from", None)
                elif s["do"] == "start" and st.get("kind") == "review":
                    new = ops["review"](task, st)
                elif s["do"] == "start":
                    new = ops["start"](task, st, s["role"], s["parent"])
                    st.pop("from", None)
                elif s["do"] == "back":
                    new = ops["back_all"](s["runs"]) if s.get("runs") else ops["commit"](s["run"], s["note"]) if s.get("same") else ops["back"](s["run"], s.get("note", ""))
                    st["from"], st["rounds_used"] = s["src"], int(st.get("rounds_used") or 0) + 1
                elif s["do"] == "again":
                    new = ops["again"](s["run"]) or ops["start"](task, st, "review", s["run"])
                    st.pop("from", None)
                else:
                    new = None
                    if s["do"] == "stop":
                        st["stop"] = s["why"]
                    else:
                        st["rounds_used"] = 0
                st.pop("stop", None) if s["do"] != "stop" else None
                new = ", ".join(map(str, new)) if isinstance(new, list) else new
                _note(st, s["why"] + (" → Lauf %s" % new if new else ""))
                did.append(dict(s, task=task, new_run=new))
                audit("ablauf.step", task, do=s["do"], run=st.get("acted") or "", new_run=new or "", **({"why": s["why"][:200]} if s["do"] == "stop" else {}))
            except UserError as e:
                st["stop"] = "Angehalten: %s" % str(e)[:300]
                _note(st, st["stop"])
                audit("ablauf.step", task, do="stop", run=st.get("acted") or "", why=str(e)[:200])
            all_[task] = st
            _save(store, all_)
        return did
    finally:
        _LOCK.release()


def _decide(task, st, crew, runs_of, now_of, busy_of=None, talks=None):
    busy = busy_of() if busy_of else ()
    if talks and st.get("kind") != "review" and (s := talks.next(task)):
        return s
    if st.get("kind") == "review":
        return decide_review(crew.get(task) or {}, runs_of(task), st, now_of(task, st) if now_of else {}, busy)
    return decide(crew.get(task) or {}, runs_of(task), st, busy)


def resume(store, task):
    """Nach deiner Antwort in einem Gespräch: ein Halt gilt nicht mehr, der Ablauf sieht neu hin."""
    all_ = load(store)
    if (all_.get(task) or {}).pop("stop", None):
        _note(all_[task], "Weiter nach deiner Antwort")
        _save(store, all_)


def view(store, crew, runs_of, now_of=None, busy_of=None, talks=None):
    """Stand und nächster Schritt je Aufgabe mit eingeschaltetem Ablauf, für die Weiche."""
    out = {}
    for task, st in load(store).items():
        nxt = None
        if st.get("on"):
            try:
                nxt = _decide(task, st, crew, runs_of, now_of, busy_of, talks)
            except UserError as e:
                nxt = _step("stop", str(e), who="du")
        out[task] = dict(st, rounds=st.get("rounds", ROUNDS), next=nxt)
    return out


def pick(ids, busy):
    """Agent für eine Rolle: der erste der Besetzung, der gerade nirgends arbeitet (Ersatz springt ein)."""
    return next((a for a in ids or [] if a not in busy), None)
