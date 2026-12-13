"""Änderungen je Aufgabe (2026.50.4, erster Teil von «f-changes»): welche Commits welches Akzeptanzkriterium umsetzen.

Reine Funktionen, ohne Git und ohne Datenbank: Sie bekommen die Kriterien eines Laufs und die Commits aus dessen Ergebnis
(`git log --format="%h %s"`, siehe agent_scripts.result_script) und ordnen zu. Die Regel für Agenten steht in der Vorlage
`prompts/agent-task.md`: ein Commit je Kriterium oder Teilschritt, die Nachricht beginnt mit dem Kriterium («AK2: …»).
Für deine eigenen Commits gilt dieselbe Form freiwillig; erkannt wird auch «Refs: DLP-124 AK2» in der ersten Zeile.

Daraus entstehen Hinweise für die Freigabe: Commit ohne Kriterium, Kriterium ohne Commit, Datei ohne Begründung.
Hinweise sind keine Sperre; sie sagen nur, wo der Bericht nicht zum Code passt.
"""
import re

MAX_COMMITS = 60
# «AK2: …», «AK1-3: …», «AK1, AK3: …», «AK1+AK2 …», «AK6–8 …»; auch klein geschrieben. Nur am Anfang oder nach «Refs: <KEY>».
# Jede Nummer und jeder Bereich zählt nur als ganzes Wort: «AK100», «AK1-100» oder «AK2foo» sind keine Zuordnung (Review 2026.50.4).
_TOK = re.compile(r"AK\s?(\d+)(?:\s*[-–]\s*(?:AK\s?)?(\d+))?(?![\w-])", re.I)
_SEP = re.compile(r"\s*[,+/&]\s*(?=AK)", re.I)
_LEAD = re.compile(r"^\s*\[?\s*(?=AK)", re.I)
_REFS = re.compile(r"\bRefs?:\s*(?:[A-Z][A-Z0-9_]*-\d+\s+)?(?=AK)", re.I)


def _ak_list(s, pos):
    """Liste von Kriterien ab pos («AK1, AK3», «AK1-3»), oder None, wenn ein Teil davon keine gültige Nummer ist."""
    out = []
    while True:
        m = _TOK.match(s, pos)
        if not m:
            return None
        lo, hi = int(m.group(1)), int(m.group(2) or m.group(1))
        if not (1 <= lo <= hi <= 99 and hi - lo < 20):
            return None
        out += [n for n in range(lo, hi + 1) if n not in out]
        sep = _SEP.match(s, m.end())
        if not sep:
            return out
        pos = sep.end()


# Commits ohne Kriterium, die ausdrücklich keines brauchen (wie im Plan: «Vorbereitung» oder «Aufräumen»).
KINDS = (("prep", ("vorbereitung", "prep", "chore")), ("cleanup", ("aufräumen", "cleanup", "refactor")),
         ("review", ("review",)), ("docs", ("doku", "docs")), ("merge", ("merge",)))
KIND_LABEL = {"prep": "Vorbereitung", "cleanup": "Aufräumen", "review": "Review-Punkt", "docs": "Doku", "merge": "Merge"}


def refs(subject):
    """Kriterien eines Commits aus seiner ersten Zeile: {"ak": [Nummern], "kind": "ak" | "prep" | … | ""}."""
    s = str(subject or "")
    for m in (_LEAD.match(s), _REFS.search(s)):
        out = _ak_list(s, m.end()) if m else None
        if out:
            return {"ak": out, "kind": "ak"}
    head = s.strip().lower()
    for kind, words in KINDS:
        if any(head.startswith(w) and (len(head) == len(w) or not head[len(w)].isalnum()) for w in words):
            return {"ak": [], "kind": kind}
    return {"ak": [], "kind": ""}


def union(commit_lists):
    """Commits mehrerer Läufe derselben Aufgabe ohne Doppelte (gleicher Kurz-Hash), in der Reihenfolge, in der sie kamen."""
    seen, out = set(), []
    for lst in commit_lists:
        for c in lst or []:
            sha = str((c or {}).get("sha") or "")[:12]
            if sha and sha not in seen and len(out) < MAX_COMMITS:
                seen.add(sha)
                out.append({"sha": sha, "subject": str(c.get("subject") or "")[:200]})
    return out


def by_criterion(criteria, commits, without_reason=0):
    """Kriterien mit ihren Commits und Hinweisen.

    criteria: [{"n": 1, "text": …}, …] (wie im Lauf); commits: [{"sha", "subject"}, …].
    Ergebnis: {"rows": {n: [commits]}, "loose": [Commits ohne Kriterium], "other": [Vorbereitung, Aufräumen, …],
    "unknown": [Commits mit einer Nummer, die es nicht gibt], "missing": [Kriterien ohne Commit], "hints": [Sätze]}.
    Ohne Commits gibt es keine Hinweise: dann ist (noch) nichts zu vergleichen."""
    # Nur Kriterien aus dem Auftrag zählen; was der Agent zusätzlich gemeldet hat («nicht im Auftrag», extra), nicht (Review 2026.50.4)
    nums = [int(c["n"]) for c in criteria or [] if str(c.get("n", "")).isdigit() and not c.get("extra")]
    rows = {n: [] for n in nums}
    loose, other, unknown = [], [], []
    for c in commits or []:
        r = refs(c.get("subject"))
        item = {"sha": c.get("sha", ""), "subject": c.get("subject", ""), "ak": r["ak"], "kind": r["kind"]}
        if r["kind"] == "ak":
            hit = [n for n in r["ak"] if n in rows]
            for n in hit:
                rows[n].append(item)
            if len(hit) < len(r["ak"]):
                unknown.append(item)
        elif r["kind"]:
            other.append(item)
        else:
            loose.append(item)
    missing = [n for n in nums if not rows[n]] if commits else []
    hints = []
    if commits:
        if loose:
            hints.append("%d Commit%s ohne Kriterium (%s). Die Nachricht sollte mit «AK<Nr>:» beginnen, sonst «Vorbereitung:» oder «Aufräumen:»."
                         % (len(loose), "" if len(loose) == 1 else "s", ", ".join(x["sha"] for x in loose[:5]) + (" …" if len(loose) > 5 else "")))
        if unknown:
            hints.append("%d Commit%s ein Kriterium, das es im Auftrag nicht gibt (%s)."
                         % (len(unknown), " nennt" if len(unknown) == 1 else "s nennen", ", ".join(x["sha"] for x in unknown[:5])))
        if missing and nums:
            hints.append("Kriteri%s %s ohne Commit." % ("um" if len(missing) == 1 else "en", ", ".join("AK%d" % n for n in missing)))
    if without_reason:
        hints.append("%d Datei%s ohne Begründung im Bericht (Abschnitt «Was und warum»)." % (without_reason, "" if without_reason == 1 else "en"))
    return {"rows": rows, "loose": loose, "other": other, "unknown": unknown, "missing": missing, "hints": hints}


def view(criteria, commits, without_reason=0):
    """Für die Oberfläche: je Kriterium seine Commits (Liste in der Reihenfolge der Kriterien) und die Hinweise."""
    b = by_criterion(criteria, commits, without_reason)
    return {"criteria": [{"n": n, "commits": b["rows"][n]} for n in b["rows"]], "loose": b["loose"], "other": b["other"],
            "unknown": b["unknown"], "missing": b["missing"], "hints": b["hints"], "commits": len(commits or [])}
