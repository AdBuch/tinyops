"""Was nicht lief, wie es sollte (2026.53.11, Wunsch vom 30.12.): Reibung aus Läufen, Gesprächen, Ablauf und Verlauf für den Nutzungsbericht.

Fachbereich Prüfen und Nutzung, nur Regeln, ohne App. Es wird nichts zusätzlich erfasst: Alles steht schon in den Läufen und im Verlauf,
hier wird es gezählt. In den Bericht kommen Anzahl, Rolle, Agent und die Meldung als Vorlage (ux.template: ohne Ticket-Keys, Zahlen und
Zitate), nie Ticket-Titel, Nachrichten oder Code. Jede Zeile hat eine feste Kennung, damit sich Wochen vergleichen lassen."""
import json
from collections import Counter, defaultdict

import relay
import talk
import ux

LAB = {"plan": "Planen", "develop": "Entwickeln", "review": "Review", "test": "Test", "coordinate": "Koordinieren"}
WHAT = {
    "run.failed": ("Läufe", "Lauf endete ohne Ergebnis"), "run.noreport": ("Läufe", "Fertig, aber kein Bericht"), "run.dirty": ("Läufe", "Fertig, aber nicht alles committet"),
    "run.unproven": ("Läufe", "Entwickelt ohne einen Beleg (tinyops-check)"), "run.red": ("Läufe", "Fertig gemeldet mit rotem Beleg"), "run.open_ak": ("Läufe", "Fertig, aber Kriterien offen"),
    "run.lost_session": ("Läufe", "Sitzung war weg, neu angefangen"), "loop.rounds": ("Kreislauf", "Aufgabe mit mehr als zwei Runden Entwickeln"),
    "flow.stop": ("Ablauf", "Ablauf hielt an"), "ask.slow": ("Fragen an dich", "Agent wartete über 30 Minuten auf deine Antwort"),
    "talk.auto": ("Gespräche", "Antwort nur im Text, nicht mit tinyops-say gemeldet"), "talk.none": ("Gespräche", "Nachricht blieb ohne Antwort"), "talk.split": ("Gespräche", "Agenten wurden sich nicht einig"), "talk.lost": ("Gespräche", "Antwort auf eine unbekannte Nummer"),
    "talk.wrong": ("Gespräche", "tinyops-say falsch aufgerufen"), "talk.waiting": ("Gespräche", "Frage oder Einwand nie zugestellt"), "action.failed": ("tinyops", "Aktion schlug fehl")}


def _js(v, empty):
    try:
        return json.loads(v) if isinstance(v, str) and v else (v or empty)
    except ValueError:
        return empty


def collect(runs, audit_rows, since, labels=None):
    """[{id, area, what, n, who, sample}], häufigste zuerst. runs: Zeilen aus dem Store; audit_rows: Verlauf."""
    hits = defaultdict(lambda: {"n": 0, "who": Counter(), "why": Counter()})

    def hit(kind, who="", why=""):
        h = hits[kind]
        h["n"] += 1
        if who:
            h["who"][who] += 1
        if why:
            h["why"][ux.template(why, 110)] += 1
    by, recent = defaultdict(list), [r for r in runs if (r.get("created") or 0) >= since]
    for r in runs:
        by[r.get("ticket")].append(r)
    for r in recent:
        phase, st = r.get("phase") or "develop", r.get("status")
        who = "%s · %s" % (LAB.get(phase, phase), r.get("agent") or "?")
        if st in ("fehlgeschlagen", "abgelaufen", "verloren"):
            hit("run.failed", who, "%s: %s" % (st, r.get("note") or "ohne Angabe"))
        if str(r.get("fresh") or "") == "1":
            hit("run.lost_session", who)
        for q in _js(r.get("qa"), []):
            if isinstance(q, dict) and q.get("ts_q") and q.get("ts_a") and q["ts_a"] - q["ts_q"] > 1800:
                hit("ask.slow", who)
        if st == "fertig":
            answer = talk.only_talk(r.get("ask"))
            if not str(r.get("summary") or "").strip() and not answer:
                hit("run.noreport", who)
            if phase == "develop":
                checks, crit = _js(r.get("checks"), []), _js(r.get("ak"), [])
                if (_js(r.get("result"), {}) or {}).get("dirty"):
                    hit("run.dirty", who)
                if not checks and not answer:
                    hit("run.unproven", who)
                last = {str(c.get("cmd")): c for c in checks if isinstance(c, dict)}        # nur der jüngste Stand je Befehl
                if any(c.get("exit") not in (0, "0", None) for c in last.values()):
                    hit("run.red", who)
                if any(isinstance(c, dict) and c.get("state") in ("open", "unclear") for c in crit):
                    hit("run.open_ak", who)
        for m in relay.load(r.get("says"), wrong=True):
            hit("talk.wrong", who, m.get("text"))
    for rs in by.values():
        if not any((r.get("created") or 0) >= since for r in rs):
            continue
        own = [r for r in rs if not r.get("mr") and (r.get("created") or 0) >= since]
        if sum(1 for r in own if (r.get("phase") or "develop") == "develop" and not talk.only_talk(r.get("ask"))) > 3:
            hit("loop.rounds")
        still = any(r.get("status") in relay.BUSY for r in rs)
        for t in talk.threads(rs):
            if not any(m["run"] in {r["id"] for r in own} for m in t["items"]):
                continue
            pair = "%s → %s" % (relay.LABEL.get(t["from"]["role"], "?"), relay.LABEL.get(t["to"], "?"))
            if any(m["auto"] for m in t["items"]):
                hit("talk.auto", pair)
            if t["lost"]:
                hit("talk.lost", pair)
            elif t["kind"] != "hinweis" and ("Keine Antwort" in t["why"] or (t["items"][0]["du"] and len(t["items"]) < 2)):
                hit("talk.none", pair)
            elif "nicht einig" in t["why"] or (t["items"][0]["du"] and len(t["items"]) >= 2):
                hit("talk.split", pair)
            elif t["state"] in talk.OPEN and t["kind"] != "hinweis" and not still:
                hit("talk.waiting", pair)
    for a in audit_rows or []:
        if (a.get("ts") or 0) < since:
            continue
        d = a.get("detail") if isinstance(a.get("detail"), dict) else {}
        if a.get("action") == "ablauf.step" and d.get("do") == "stop":
            hit("flow.stop", why=d.get("why") or "ohne Angabe")
        elif not a.get("ok", True):
            hit("action.failed", (labels or {}).get(a.get("action"), a.get("action") or "?"), d.get("error") or d.get("why") or "")
    out = [{"id": k, "area": WHAT[k][0], "what": WHAT[k][1], "n": h["n"], "who": h["who"].most_common(3), "why": h["why"].most_common(3)} for k, h in hits.items()]
    return sorted(out, key=lambda x: (-x["n"], x["id"]))


def talk_stats(runs, since):
    """Wie die Gespräche laufen: Anzahl je Art, wie viele geklärt, wie viele an dich gingen."""
    by, kinds, ends = defaultdict(list), Counter(), Counter()
    for r in runs:
        by[r.get("ticket")].append(r)
    for rs in by.values():
        ids = {r["id"] for r in rs if (r.get("created") or 0) >= since}
        for t in talk.threads(rs):
            if t["items"][0]["run"] not in ids:
                continue
            kinds[t["kind"]] += 1
            if t["kind"] != "hinweis":
                ends["du" if t["items"][0]["du"] or t["state"] == "du" else "selbst" if t["state"] in ("geklärt", "einig") else "offen"] += 1
    return kinds, ends


def md(items, stats, before=None):
    """Abschnitt für den Bericht. before: {id: Anzahl} aus dem gleich langen Zeitraum davor."""
    kinds, ends = stats
    if not items and not kinds:
        return []
    L = ["## Was nicht lief, wie es sollte (aus Läufen, Gesprächen und Verlauf)"]
    if items:
        L += ["| Kennung | Bereich | Was | Anzahl | davor | Wo am meisten | Häufigste Meldung |", "|---|---|---|---|---|---|---|"]
        cell = lambda t: str(t).replace("|", "/")
        for x in items:
            L.append("| %s | %s | %s | %d | %s | %s | %s |" % (x["id"], x["area"], x["what"], x["n"], (before or {}).get(x["id"], 0) if before is not None else "–",
                                                         cell(", ".join("%s %d" % kv for kv in x["who"])) or "–", cell("; ".join("%s (%d)" % kv for kv in x["why"])) or "–"))
    if kinds:
        L += ["", "Gespräche: %s. Fragen und Einwände: %d selbst geklärt, %d durch dich, %d offen." % (
            ", ".join("%d %s" % (n, talk.KINDS[k]) for k, n in kinds.most_common()), ends["selbst"], ends["du"], ends["offen"])]
    return L + [""]


def report(runs, audit_rows, since, now, labels=None):
    """(Abschnitt, kurze Hinweise). Verglichen wird mit dem gleich langen Zeitraum davor."""
    items, start = collect(runs, audit_rows, since, labels), since - (now - since)
    prev = collect([r for r in runs if (r.get("created") or 0) < since], [a for a in audit_rows or [] if (a.get("ts") or 0) < since], start, labels)
    return md(items, talk_stats(runs, since), {x["id"]: x["n"] for x in prev}), ["%s: %s, %d×" % (x["area"], x["what"], x["n"]) for x in items[:3] if x["n"] >= 2]
