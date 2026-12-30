"""Slot 4 (2026.53.7): Entwürfe in GitLab ersetzen, als eigener Ablauf (Fachbereich Review, E14).

Die Reihenfolge steht in replace() und ist dieselbe wie vorher in ReviewArea.review_drafts:

1. version   – Diff-Version, auf der das Review lief (sonst die neueste), und der Plan je Befund (schreibt nichts)
2. entfernen – eigene Entwürfe in GitLab löschen: nur, was in der Datenbank vermerkt ist UND die Marke trägt
3. vergessen – alle lokal vermerkten Entwürfe dieses MR aus der Datenbank nehmen
4. anlegen   – je Befund einen Entwurf anlegen (Position, sonst erste Zeile, sonst allgemein: create_one) und sofort vermerken
5. vermerken – je Lauf speichern, wo seine Befunde gelandet sind (Liste in tinyops)
6. melden    – Log, wenn Entwürfe allgemein statt an der Zeile landen, und Audit

GitLab-Client, Store, Läufe und Audit sind Adapter (Ports), die area_review.py füllt; Token, Demo und Auswahl der Befunde prüft der
Aufrufer vorher. Abgeschickt wird nie; die Grenze für GitLab bleibt gitlab_review.ALLOWED. progress.done nennt die abgeschlossenen
Schritte. Bei einem Teilfehler bleibt stehen, was schon geschehen ist (Ist-Stand in tests/test_draftflow.py). Regeln für Teilfehler und
Wiederaufnahme sind eine eigene Fix-Entscheidung (AUD-05) und hier bewusst nicht geändert.
"""
from dataclasses import dataclass
from typing import Any, Callable

import gitlab_review
import review_findings as rfind
from common import HttpStatus, UserError

STEPS = ("version", "entfernen", "vergessen", "anlegen", "vermerken", "melden")


@dataclass
class Ports:
    gitlab: Any                       # versions, version, drafts, delete, create (gitlab_review.Drafts oder Ersatz)
    drafts_of: Callable               # (pid, iid) → vermerkte Entwürfe [{draft_id, …}]
    draft_forget: Callable            # (pid, iid, draft_id)
    draft_add: Callable               # (pid, iid, draft_id, run, sha)
    save_placed: Callable             # (lauf, [wo gelandet]) – speichert beim Lauf, wo seine Befunde gelandet sind
    audit: Callable                   # (**detail)
    log: Any                          # Logger mit info()


class Progress:
    """Welche Schritte abgeschlossen sind; failed_at nennt den Schritt, in dem ein Fehler kam."""

    def __init__(self):
        self.done, self.failed_at = [], None

    def did(self, step):
        self.done.append(step)


def replace(mr, findings, runs, lang, ports, progress=None):
    """Ersetzt die eigenen Entwürfe am MR durch neue aus `findings` (je Befund `run` gesetzt). `runs` sind die Läufe der Auswahl,
    in ihrer Reihenfolge. Ergibt die Antwort für die Oberfläche wie bisher."""
    prog = progress if progress is not None else Progress()
    step = STEPS[0]
    try:
        gl = ports.gitlab
        pid, iid = int(mr["project_id"]), int(mr["iid"])
        ver, old_stand = gitlab_review.pick_version(gl.versions(pid, iid), mr.get("sha") or "")
        if not ver:
            raise UserError("GitLab nennt keine Diff-Version für diesen MR.")
        planned = gitlab_review.plan(findings, gl.version(pid, iid, int(ver["id"])), lang=lang)
        prog.did(step)

        step = "entfernen"
        mine = {d["draft_id"] for d in ports.drafts_of(pid, iid)}
        removed = 0
        for d in gl.drafts(pid, iid):                        # nur eigene: in der Datenbank vermerkt UND mit Marke
            if d.get("id") in mine and gitlab_review.MARK in (d.get("note") or ""):
                gl.delete(pid, iid, int(d["id"]))
                removed += 1
        prog.did(step)

        step = "vergessen"
        for did in mine:
            ports.draft_forget(pid, iid, did)
        prog.did(step)

        step = "anlegen"
        made, general, why, placed = 0, 0, {}, []
        sha = mr.get("sha") or ""
        fix = (lambda n: gitlab_review.checked_note(n, sha, lang)) if old_stand else (lambda n: n)
        for p in planned:
            d, p = create_one(gl, pid, iid, p, fix, ports.log)
            if d.get("id"):
                ports.draft_add(pid, iid, int(d["id"]), p["finding"]["run"], sha)
                made += 1
                placed.append({"run": p["finding"]["run"], "at": rfind.where(p["finding"]), "text": p["finding"]["text"][:80], "how": p["how"],
                               "why": p.get("why") or p.get("why_end") or ""})
                if not p["position"]:
                    general += 1
                    why[p.get("why") or "?"] = why.get(p.get("why") or "?", 0) + 1
        prog.did(step)

        step = "vermerken"                                    # 2026.51.5: wo jeder Befund gelandet ist, für die Liste in tinyops
        for w in runs:
            ports.save_placed(w, [x for x in placed if x["run"] == w["id"]])
        prog.did(step)

        step = "melden"
        if general:
            ports.log.info("Review-Entwürfe an !%s: %d an der Zeile, %d allgemein (%s)", iid, made - general, general,
                           ", ".join("%s: %d" % kv for kv in sorted(why.items())))
        ports.audit(mr=iid, created=made, positioned=made - general, general=general, replaced=removed, why=why, lang=lang)
        prog.did(step)
    except Exception:
        prog.failed_at = step
        raise
    return {"created": made, "positioned": made - general, "general": general, "why": why, "replaced": removed, "old": old_stand,
            "url": mr.get("url") or "", "placed": placed}


def create_one(gl, pid, iid, p, fix, log):
    """Einen Entwurf anlegen. Lehnt GitLab die Position ab (400/422): Bereich → erste Zeile (2026.51.5) → allgemein (2026.49.8),
    lieber allgemein als gar nicht. Andere Fehler brechen ab. Ergibt (Antwort, Plan so, wie er angelegt wurde)."""
    tries = [(p["note"], p["position"], {})]
    if p.get("single"):
        tries.append((p["single_note"], p["single"], {"how": "alt" if p["finding"].get("side") == "old" else "zeile",
                                                      "why": "Bereich von GitLab abgelehnt"}))
    if p["position"]:
        tries.append((p.get("general") or p["note"], None, {"how": "allgemein", "why": "von GitLab abgelehnt"}))
    for n, (note, pos, change) in enumerate(tries):
        try:
            return gl.create(pid, iid, fix(note), pos), dict(p, position=pos, **change)
        except HttpStatus as e:
            if not pos or e.code not in (400, 422) or n == len(tries) - 1:
                raise
            log.info("Review-Entwurf an %s abgelehnt (HTTP %s%s), nächster Versuch", rfind.where(p["finding"]),
                     e.code, ", Bereich" if pos.get("line_range") else "")
