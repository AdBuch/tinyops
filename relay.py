"""Agenten sprechen über tinyops miteinander (2026.51.2, Wunsch vom 16.12.).

Fachbereich Agentenläufe. Ein Agent schreibt mit `tinyops-say ROLLE "Nachricht"` an eine andere Rolle derselben Aufgabe
(Koordinator, Planer, Entwickler, Reviewer, Tester oder alle). tinyops sammelt das mit dem Bericht ein und zeigt es in der Runde; zugestellt wird
auf deinen Klick (Mensch im Loop, keine Token-Kaskade zwischen Agenten). Zustellen heisst: in die Sitzung des Empfängers, wie
«Weiterführen», mit Absender im Text. Dasselbe für die letzte Antwort eines Agenten («weitergeben») und für deine Nachricht an alle.

Hier stehen nur Regeln und der Ablauf; das Weiterführen selbst kommt als Funktion herein (`send(run_id, text) -> {"id": neuer Lauf}`),
damit sich alles ohne App, SSH und Agenten prüfen lässt.
"""
import json

from common import UserError

LABEL = {"coordinate": "Koordinator", "plan": "Planer", "develop": "Entwickler", "review": "Reviewer", "test": "Tester", "all": "alle"}
_WORDS = {"koordinator": "coordinate", "coordinator": "coordinate", "coordinate": "coordinate", "planer": "plan", "plan": "plan", "planen": "plan", "entwickler": "develop", "develop": "develop", "dev": "develop",
          "entwickeln": "develop", "reviewer": "review", "review": "review", "tester": "test", "test": "test", "alle": "all", "all": "all"}
BUSY = ("zugewiesen", "läuft")
MAX_TEXT = 4000
_FROM = "[tinyops] Nachricht von "
_ALL = "[tinyops] An alle Agenten dieser Aufgabe:\n"


def role_of(word):
    """Rolle aus einem Wort (deutsch oder englisch, gross oder klein); None, wenn keine."""
    return _WORDS.get(str(word or "").strip().lower())


def parse_says(text):
    """Zeilen aus <nr>.say (JSON je Zeile: to, text, ts). Unbekannte Rollen und leere Texte fallen weg, höchstens 30 Nachrichten."""
    out = []
    for line in (text or "").splitlines():
        try:
            d = json.loads(line)
        except ValueError:
            continue
        if not isinstance(d, dict):
            continue
        to, t = "?" if d.get("to") == "?" else role_of(d.get("to")), str(d.get("text") or "").strip()[:MAX_TEXT]
        if to and t:
            try:
                ts = int(d.get("ts") or 0)
            except (TypeError, ValueError):
                ts = 0
            m = {"to": to, "text": t, "ts": ts, "sent": []}
            if d.get("kind") in ("frage", "einwand"):                 # 2026.53.11: Art, Bezug und Einigung (talk.py)
                m["kind"] = d["kind"]
            if d.get("re"):
                m["re"] = str(d["re"])[:20]
            if d.get("end"):
                m["end"] = True
            out.append(m)
    return ([m for m in out if m["to"] != "?"][:30] + [m for m in out if m["to"] == "?"][:10])      # falsche Aufrufe ans Ende: die Nummern der Nachrichten bleiben


def load(raw, wrong=False):
    """Gespeicherte Nachrichten eines Laufs (Spalte says) als Liste; Kaputtes zählt als keine. wrong: nur die falschen Aufrufe (für den Bericht)."""
    try:
        v = json.loads(raw or "[]")
    except ValueError:
        return []
    return [x for x in v if isinstance(x, dict) and ((x.get("to") == "?") if wrong else (x.get("to") in LABEL)) and x.get("text")] if isinstance(v, list) else []


def dump(says, raw):
    """Nachrichten zurückschreiben, falsche Aufrufe aus dem alten Stand bleiben erhalten."""
    return json.dumps(says + load(raw, wrong=True), ensure_ascii=False)


def heads(runs):
    """Je Agent der jüngste Lauf an der Aufgabe: dort geht ein Gespräch weiter."""
    last = {}
    for r in runs:
        if r.get("agent") and (r["agent"] not in last or r["id"] > last[r["agent"]]["id"]):
            last[r["agent"]] = r
    return sorted(last.values(), key=lambda r: -r["id"])


def targets(runs, to, exclude_agent=""):
    """Empfänger für eine Rolle: (Läufe zum Weiterführen, übersprungen mit Grund). Bei einer Rolle der Agent mit dem jüngsten Lauf in
    dieser Rolle, bei «alle» jeder Agent der Aufgabe ausser dem Absender. Arbeitet ein Empfänger noch, wird er übersprungen."""
    if to not in LABEL:
        raise UserError("An wen? Koordinator, Planer, Entwickler, Reviewer, Tester oder alle.")
    hs = [r for r in heads(runs) if r["agent"] != exclude_agent]
    if to != "all":
        mine = [r for r in heads([r for r in runs if (r.get("phase") or "develop") == to]) if r["agent"] != exclude_agent]
        hs = [next(h for h in heads(runs) if h["agent"] == mine[0]["agent"])] if mine else []
    picks, skipped = [], []
    for r in hs:
        if r.get("status") in BUSY:
            skipped.append({"agent": r["agent"], "run": r["id"], "why": "arbeitet noch"})
        else:
            picks.append(r)
    return picks, skipped


def compose(name, role, run_id, text):
    return "%s%s (%s, Lauf %d):\n%s" % (_FROM, name, LABEL.get(role, role), int(run_id), text)


def compose_all(text):
    return _ALL + text


def parse_ask(ask):
    """Erkennt eine zugestellte Nachricht im Auftragstext eines weitergeführten Laufs: {kind: from|all, ...} oder None."""
    a = str(ask or "")
    if a.startswith(_ALL):
        return {"kind": "all", "text": a[len(_ALL):]}
    if a.startswith(_FROM) and ":\n" in a:
        head, text = a[len(_FROM):].split(":\n", 1)
        name, _, rest = head.rpartition(" (")
        role, _, run = rest.rstrip(")").partition(", Lauf ")
        return {"kind": "from", "name": name, "role": next((k for k, v in LABEL.items() if v == role), ""), "run": int(run) if run.isdigit() else 0, "text": text}
    return None


def deliver(runs, to, text, send, exclude_agent=""):
    """Zustellen an eine Rolle oder alle. Gibt (zugestellt, übersprungen) zurück; zugestellt je Empfänger mit neuem Lauf.
    Kann niemand empfangen, gibt es einen UserError mit dem Grund, damit nichts still verloren geht."""
    text = str(text or "").strip()[:MAX_TEXT + 200]
    if not text:
        raise UserError("Die Nachricht ist leer.")
    picks, skipped = targets(runs, to, exclude_agent)
    done = []
    for r in picks:
        try:
            out = send(r["id"], text)
            done.append({"agent": r["agent"], "run": r["id"], "new_run": out["id"], "role": r.get("phase") or "develop"})
        except UserError as e:
            skipped.append({"agent": r["agent"], "run": r["id"], "why": str(e)})
    if not done:
        if skipped:
            raise UserError("Nicht zugestellt: " + "; ".join("%s %s" % (s["agent"], s["why"]) for s in skipped))
        raise UserError("Für %s gibt es an dieser Aufgabe noch keinen Lauf. Erst starten, dann zustellen." % LABEL[to])
    return done, skipped


def handle(store, body, name_of, send, audit):
    """Eine Zustellung aus der Weiche. body: {run, say} stellt die Nachricht say eines Laufs zu; {run, to, text} gibt die Antwort eines
    Laufs an eine Rolle weiter; {ticket, text} geht von dir an alle Agenten der Aufgabe. store: agent_run, agent_runs, agent_run_update.
    name_of(agent_id) -> Name, send(run_id, text) -> {"id": …}, audit(was, ticket, **angaben)."""
    b = body or {}
    if b.get("run") in (None, ""):
        ticket, text = str(b.get("ticket") or "").strip(), str(b.get("text") or "").strip()
        if not ticket:
            raise UserError("Welche Aufgabe? Die Kennung fehlt.")
        done, skipped = deliver(store.agent_runs(ticket=ticket), "all", compose_all(text[:MAX_TEXT]), send)
        audit("agent.relay", ticket, sender="du", to="all", sent=[d["new_run"] for d in done], skipped=len(skipped))
        return {"done": done, "skipped": skipped}
    try:
        src = store.agent_run(int(b["run"]))
    except (TypeError, ValueError):
        src = None
    if not src:
        raise UserError("Diesen Lauf gibt es nicht (mehr).")
    if src.get("status") in BUSY:
        raise UserError("Zustellen geht erst, wenn der Lauf fertig ist.")
    role, runs = src.get("phase") or "develop", store.agent_runs(ticket=src["ticket"])
    if b.get("say") not in (None, ""):
        says = load(src.get("says"))
        try:
            m = says[int(b["say"])]
        except (TypeError, ValueError, IndexError):
            raise UserError("Diese Nachricht gibt es nicht (mehr).")
        if m.get("sent"):
            raise UserError("Schon zugestellt (Lauf %s)." % ", ".join(str(x) for x in m["sent"]))
        to = m["to"]
        done, skipped = deliver(runs, to, compose(name_of(src["agent"]), role, src["id"], m["text"]), send, src["agent"])
        m["sent"] = [d["new_run"] for d in done]
        store.agent_run_update(src["id"], says=dump(says, src.get("says")))
    else:
        to, text = role_of(b.get("to")), str(b.get("text") or "").strip()
        if not to:
            raise UserError("An wen? Koordinator, Planer, Entwickler, Reviewer, Tester oder alle.")
        if not text:
            raise UserError("Was soll weitergegeben werden? Der Text fehlt.")
        done, skipped = deliver(runs, to, compose(name_of(src["agent"]), role, src["id"], text[:MAX_TEXT]), send, src["agent"])
    audit("agent.relay", src["ticket"], run=src["id"], to=to, sent=[d["new_run"] for d in done], skipped=len(skipped))
    return {"done": done, "skipped": skipped}
