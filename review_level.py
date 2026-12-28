"""Art des Reviews nach dem Autor des MR (2026.53.1): Senior, Junior oder Apprentice, dazu Einstufung und Nutzen der Vorprüfung.

Fachbereich Review, Regeln ohne App. Die Stufe gilt je Autor, bleibt in tinyops und geht nie nach GitLab; der Agent erfährt nur die Stufe,
nicht den Namen, und soll sie nicht erwähnen. Der Massstab bleibt gleich, nur Ton, Tiefe und Menge ändern sich."""
import json
import re

import review_findings as rfind

KEY = "review.levels"
LEVELS = ("senior", "junior", "apprentice")
AUTHOR = re.compile(r"^[\w.@\-\[\]]{1,100}$")
TEXT = {
    "senior": "Der Autor ist sehr erfahren. Schreib kurz und auf Augenhöhe, ohne Grundlagen zu erklären. Schwerpunkt: Architektur und Grenzen, "
              "Nebenläufigkeit, Fehlerfälle, Sicherheit, Betrieb und Migration. Kleinigkeiten nur, wenn sie wirklich stören.",
    "junior": "Der Autor hat erste Berufserfahrung. Sag bei jedem Befund in einem Satz, warum er zählt, und zeig konkret, wie es besser geht. "
              "Mach klar, was vor dem Mergen geändert werden muss und was ein Vorschlag ist. Schwerpunkt: Randfälle, Tests, Lesbarkeit, Muster des Projekts.",
    "apprentice": "Der Autor ist in Ausbildung. Schreib freundlich und in einfachen Worten, ein Befund ist ein Lernschritt: was passiert, warum das ein Problem ist, "
                  "welches Prinzip dahinter steht, und ein Hinweis oder eine Frage, die zur Lösung führt. Die fertige Lösung nur bei Sicherheit oder Datenverlust. "
                  "Höchstens sieben Befunde, die wichtigsten zuerst; weitere kleine fasst du im Bericht zusammen. Nenn im Bericht auch, was gut gelungen ist.",
}
SAME = ("Der Massstab ist für alle gleich: Fehler, Sicherheitslücken und Datenverlust nennst du immer alle, mit derselben Schwere. "
        "Erwähne die Erfahrung des Autors weder in Befunden noch im Bericht.")
GRADES = {"ready": "bereit zum Mergen", "minor": "mit kleinen Punkten", "not_yet": "noch nicht", "open": "ohne Urteil"}
_VERDICT = re.compile(r"(?P<not_yet>noch nicht|not yet|not ready)|(?P<minor>mit kleinen punkten|minor)|(?P<ready>bereit zum mergen|ready to merge)", re.I)
SEV = ("hoch", "mittel", "klein")


def load(raw):
    try:
        d = json.loads(raw or "{}")
    except ValueError:
        return {}
    return {k: v for k, v in d.items() if v in LEVELS} if isinstance(d, dict) else {}


def ident(host, author):
    return "%s:%s" % ("github" if host == "github" else "gitlab", (author or "").lower())


def of(levels, item):
    return levels.get(ident(item.get("host"), item.get("author")), "")


def put(levels, host, author, level):
    """Neue Zuordnung; leere Stufe nimmt sie weg. ValueError bei ungültigen Angaben."""
    if not AUTHOR.match(str(author or "")) or level not in LEVELS + ("",):
        raise ValueError("Autor oder Stufe ungültig (senior, junior, apprentice oder leer).")
    out = {k: v for k, v in levels.items() if k != ident(host, author)}
    if level:
        out[ident(host, author)] = level
    return out


def context(level):
    """Abschnitt für den Auftrag an den Reviewer; ohne Stufe leer."""
    return ["## Für wen du schreibst", "", TEXT[level], "", SAME, ""] if level in TEXT else []


# -- Bewertung
def _same(r, f):
    return (r.get("at"), r.get("text")) == (rfind.where(f), f["text"][:80])


def rated(rows, f):
    """Deine Bewertung eines Befunds: 1 nützlich, -1 daneben, 0 keine."""
    return next((r["v"] for r in rows or [] if isinstance(r, dict) and _same(r, f)), 0)


def rate(rows, f, value):
    if value not in (1, -1, 0):
        raise ValueError("Bewertung ist 1, -1 oder 0.")
    keep = [r for r in rows or [] if isinstance(r, dict) and not _same(r, f)]
    return keep + ([{"at": rfind.where(f), "text": f["text"][:80], "v": value}] if value else [])


def grade(summary, findings):
    """Einstufung des MR aus Urteil des Agenten und Befunden; das Strengere gilt. Was du als «daneben» bewertet hast, zählt nicht."""
    count = {s: sum(1 for f in findings if f["severity"] == s and f.get("rated") != -1) for s in SEV}
    m = _VERDICT.search((summary or "")[:400])
    said = m.lastgroup if m else "open"
    out, why = said, "Urteil des Agenten" if m else "Der Agent hat kein Urteil genannt"
    if count["hoch"] and said != "not_yet":
        out, why = "not_yet", "%d Befund%s mit Schwere hoch" % (count["hoch"], "" if count["hoch"] == 1 else "e")
    elif count["mittel"] and said in ("ready", "open"):
        out, why = "minor", "%d Befund%s mit Schwere mittel" % (count["mittel"], "" if count["mittel"] == 1 else "e")
    return {"grade": out, "label": GRADES[out], "why": why, "said": GRADES[said], "count": count}


def quality(runs, agent):
    """Wie oft waren Befunde dieses Agenten nützlich, über alle bewerteten Reviews (`runs`: Zeilen mit agent und mr als JSON)."""
    up = down = 0
    for r in runs:
        if r.get("agent") != agent or not r.get("mr"):
            continue
        try:
            rows = (json.loads(r["mr"]) or {}).get("rated") or []
        except (ValueError, AttributeError):
            continue
        up += sum(1 for x in rows if x.get("v") == 1)
        down += sum(1 for x in rows if x.get("v") == -1)
    return {"up": up, "down": down}
