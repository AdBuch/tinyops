"""Rollen je Aufgabe für die Weiche (2026.50.2): wer plant, entwickelt, reviewt und testet.

Fachbereich Agentenläufe. Hier stehen nur die Regeln; gespeichert wird über einen hineingereichten Speicher mit `kv_get`/`kv_set`
(SQLite, Tabelle `kv`, Schlüssel `crew`), protokolliert über eine hineingereichte Funktion. Gestartet wird hier nichts: das macht
weiter der Auftragsdialog mit allen Sperren (restricted, Kontingent, ein Lauf je Ordner).

Je Rolle eine Liste von Agenten-IDs in Reihenfolge: bei Planern alle gleichberechtigt (höchstens 3), bei Entwickler, Reviewer und
Tester der erste als Haupt-Agent und bis zu zwei als Ersatz. 2026.53.12: ebenso der Koordinator (E27), der vor dem ersten Schritt einrichtet.
2026.53.5: Bei Reviewern steht mit `review_mode: "all"` jeder für sich: alle prüfen denselben Stand. Ohne die Angabe bleibt es beim Ersatz.
"""
import json

import coordinator
from common import UserError

KEY = "crew"
MAX = {coordinator.PHASE: 3, "plan": 3, "develop": 3, "review": 3, "test": 3}      # 2026.53.12: Koordinator mit bis zu zwei Ersatz (E27)
LABEL = {coordinator.PHASE: coordinator.ROLE, "plan": "Planer", "develop": "Entwickler", "review": "Reviewer", "test": "Tester"}
KEEP = 300                      # so viele Aufgaben merkt sich tinyops; neueste zuletzt, alte fallen weg


def parse(body, known):
    """(Aufgabe, Rollen) aus einer Anfrage; known: IDs der eingerichteten Agenten. UserError mit verständlichem Satz, wenn etwas nicht stimmt."""
    task = str((body or {}).get("task") or "").strip()
    if not task or len(task) > 120:
        raise UserError("Welche Aufgabe? Die Kennung fehlt.")
    roles = body.get("roles")
    if not isinstance(roles, dict):
        raise UserError("Rollen fehlen.")
    out = {}
    for k, most in MAX.items():
        v = roles.get(k) or []
        if not isinstance(v, list):
            raise UserError("%s: Liste von Agenten erwartet." % LABEL[k])
        ids = []
        for x in v:
            x = str(x)
            if x not in known:
                raise UserError("Diesen Agenten gibt es nicht: %s" % x[:40])
            if x not in ids:
                ids.append(x)
        if len(ids) > most:
            raise UserError("%s: höchstens %d." % (LABEL[k], most))
        if ids:
            out[k] = ids
    if roles.get("review_mode") == "all" and len(out.get("review") or []) > 1:
        out["review_mode"] = "all"
    return task, out


def merged(crew, task, roles):
    """Neue Gesamtbesetzung: die Aufgabe ans Ende (neueste), leere Rollen löschen die Aufgabe, höchstens KEEP Aufgaben."""
    crew = {k: v for k, v in (crew or {}).items() if k != task}
    if roles:
        crew[task] = roles
    return dict(list(crew.items())[-KEEP:])


def summary(roles):
    return " · ".join("%s: %s%s" % (LABEL[k], ", ".join(roles[k]), " (alle prüfen)" if k == "review" and panel(roles) else "") for k in MAX if roles.get(k)) or "leer"


def panel(roles):
    """Reviewer, die alle prüfen sollen; [] beim bisherigen Weg (einer prüft, die anderen sind Ersatz)."""
    ids = (roles or {}).get("review") or []
    return list(ids) if (roles or {}).get("review_mode") == "all" and len(ids) > 1 else []


def load(store):
    try:
        crew = json.loads(store.kv_get(KEY) or "{}")
    except ValueError:
        return {}
    return crew if isinstance(crew, dict) else {}


def save(store, body, known, audit):
    """Besetzung einer Aufgabe setzen. audit(action, target, **detail) protokolliert; gibt {crew} zurück."""
    task, roles = parse(body, known)
    crew = merged(load(store), task, roles)
    store.kv_set(KEY, json.dumps(crew, ensure_ascii=False))
    audit("crew.set", task, crew=summary(roles))
    return {"crew": crew}
