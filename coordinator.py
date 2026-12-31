"""Koordinator-Rolle (Endspurt A, E27, Wunsch vom 18.12.: «eigener Agent für Koordination und Deployment»).

Fachbereich Agentenläufe, nur Regeln, ohne App. Der Koordinator ist ein eigener Agent mit dem Befehl `/coordinator`. Er ändert keinen
Code: Er richtet eine Aufgabe ein (Branch-Karte lesen, Universum anlegen und starten über `tinyops-env`, Agent-Branches über
`tinyops-branch`) und schreibt in seinem Bericht, was steht und was fehlt. Mit eingeschaltetem Ablauf startet tinyops danach den ersten
Arbeitsschritt (Planen, wenn ein Planer besetzt ist, sonst Entwickeln) auf Projekt und Branch des Koordinators, mit seinem Bericht im
Auftrag. Hat er doch Code geändert (Commits oder offene Dateien), hält der Ablauf an: dann entscheidest du.

Was hier nicht steht und bei dir bleibt: Feature-Branch aus dem Ticket anlegen und pushen (E33), Universum stoppen, entfernen und
bearbeiten, Abnahme. Kubernetes kommt mit `f-k8s`."""
import briefing

PHASE = "coordinate"
LABEL = "Koordinieren"          # Phase, wie «Planen»
ROLE = "Koordinator"            # Rolle in der Besetzung, wie «Planer»
CMD = "/coordinator"
TEMPLATE = "agent-coordinate"
WORDS = ("coordinator", "koordinator", "koordinieren")
MAX_REPORT = 6000


def changed(run):
    """Was ein Koordinator-Lauf am Code geändert hat, als kurzer Text, sonst ''. run: norm() des Ablaufs (commits, files, dirty).
    files zählt auch, was ohne neuen Commit anders ist als der Ausgangsstand, z. B. nach einem Wechsel auf einen älteren Commit."""
    c, f, d = int(run.get("commits") or 0), int(run.get("files") or 0), int(run.get("dirty") or 0)
    parts = ((["%d Commit%s" % (c, "" if c == 1 else "s")] if c else []) + (["%d Datei%s anders als der Ausgangsstand" % (f, "" if f == 1 else "en")] if f else [])
             + (["%d nicht committete Datei%s" % (d, "" if d == 1 else "en")] if d else []))
    return ", ".join(parts[:-1]) + " und " + parts[-1] if len(parts) > 1 else "".join(parts)


def next_role(roles):
    """Erster Arbeitsschritt nach dem Koordinator: Planen vor Entwickeln. None, wenn keiner der beiden besetzt ist."""
    roles = roles or {}
    return "plan" if roles.get("plan") else "develop" if roles.get("develop") else None


CHECKED = ("worktree", "export")    # nur hier liest tinyops nach dem Lauf Commits und offene Dateien aus


def unchecked(run):
    """Warum sich nicht prüfen lässt, dass ein Koordinator-Lauf nichts geändert hat, sonst ''. Ohne Nachweis geht nichts von selbst weiter
    (Review vom 30.12.: im gemeinsamen Ordner zählte ein fehlendes Ergebnis als «nichts geändert»)."""
    if run.get("mode") not in CHECKED:
        return "arbeitete %s" % ("im gemeinsamen Ordner" if run.get("mode") == "shared" else "ohne eigenen Worktree")
    return "" if run.get("git") else "hat kein gelesenes Git-Ergebnis (Ordner oder Ausgangsstand nicht lesbar)"


def decide(roles, run, step):
    """Nächster Schritt nach einem fertigen Koordinator-Lauf. step(do, why, **kw) baut den Schritt (ablauf._step)."""
    blind = unchecked(run)
    if blind:
        return step("stop", "Lauf %d %s: tinyops kann nicht prüfen, ob der Koordinator Code geändert hat. Sieh selbst nach und starte den nächsten Schritt im Dialog." % (
            run["id"], blind), who="du", run=run["id"])
    why = changed(run)
    if why:
        return step("stop", "Der Koordinator ändert keinen Code, Lauf %d hat aber %s. Sieh nach (übernehmen oder verwerfen machst du), dann «Weiter»." % (
            run["id"], why), who="du", run=run["id"])
    role = next_role(roles)
    if not role:
        return step("stop", "Eingerichtet (Lauf %d), aber weder Planer noch Entwickler besetzt." % run["id"], who="du", run=run["id"])
    return step("start", "Eingerichtet: %s mit dem Bericht des Koordinators aus Lauf %d." % ("Planen" if role == "plan" else "Entwickeln", run["id"]),
                role=role, parent=run["id"], after=run["id"])


def place(r):
    """Wo ein Lauf arbeitet: sein Worktree, ohne einen der Agent. Eine Fortsetzung behält ihn, ein neuer Lauf bekommt einen eigenen."""
    return r.get("wt") or "agent:%s" % r.get("agent")


def steering(runs):
    """Die Läufe, nach denen der Ablauf entscheidet. Hat schon ein Arbeitsschritt begonnen, steuern spätere Antworten des Koordinators
    (z. B. nach einer Nachricht im Gespräch) nichts mehr: sonst gäbe es den ersten Schritt ein zweites Mal (Review vom 30.12.).
    Ausnahmen: er arbeitet gerade (dann wartet der Ablauf), oder sein jüngster Lauf hat doch Code geändert (dann hält er an);
    ein früherer zählt nicht mehr, sobald im selben Arbeitsordner ein neuerer Stand gemeldet ist."""
    newest = {place(r): r["id"] for r in sorted(runs, key=lambda r: r["id"]) if r.get("phase") == PHASE}
    work = [r for r in runs if r.get("phase") != PHASE]
    return [r for r in runs if r.get("phase") != PHASE or r.get("active") or (r["id"] > work[0]["id"] and newest[place(r)] == r["id"] and changed(r))] if work else list(runs)


def fresh_refused(run, why=""):
    """Warum ein Koordinator-Lauf ohne seine Sitzung nicht weitergehen darf, sonst ''. Der Ersatzweg «neuer Lauf mit Zusammenfassung»
    ist ein Entwickeln-Auftrag; der Koordinator würde damit Code ändern und als Arbeitsschritt zählen (Review vom 30.12.)."""
    if (run or {}).get("phase") != PHASE:
        return ""
    return "Der Koordinator kann seine Sitzung nicht fortsetzen%s. Ein neuer Lauf wäre ein Entwickeln-Auftrag; starte ihn stattdessen im Dialog neu als «Koordinieren»." % (
        " (%s)" % why.rstrip(".") if why else "")


CHECKS = ("review", "test")      # Schritte, die Code eines Vorgängers prüfen


def no_code(phase, parent):
    """Warum ein Review oder Test nicht auf diesem Vorgänger aufsetzen kann, sonst ''. parent: Zeile des Vorgänger-Laufs oder None.
    Der Koordinator ändert keinen Code; sein Branch hat nichts zu prüfen (2026.53.13)."""
    if phase in CHECKS and parent and parent.get("phase") == PHASE:
        return "Der Koordinator hat keinen Code. Zuerst planen oder entwickeln lassen."
    return ""


FOLLOW = ("plan", "develop")    # nur diese Schritte folgen auf den Koordinator; Review und Test brauchen Code


def follows(phase, parent):
    """Der Koordinator-Lauf, auf den ein neuer Schritt folgt, sonst None. parent: Zeile des Vorgänger-Laufs oder None."""
    return parent if phase in FOLLOW and parent and parent.get("phase") == PHASE else None


def handoff(v):
    """Bericht des Koordinators als Teil des Auftrags für Planer oder Entwickler. v: run_view des Koordinator-Laufs."""
    text = (v.get("summary") or "").replace(briefing.OPEN, "").replace(briefing.CLOSE, "").strip()[:MAX_REPORT] or "(Der Koordinator hat keinen Bericht geschrieben.)"
    quoted = ["> " + ln if ln.strip() else ">" for ln in text.splitlines()]      # als Zitat: zählt nie als Kriterium oder Datenblock-Ende
    return "\n".join(["", "**Eingerichtet vom Koordinator** (Lauf %s, %s). Prüf mit `tinyops-branch` und `tinyops-env` selbst nach, was davon jetzt noch stimmt:" % (
        v.get("id"), v.get("agent_name") or "Agent"), ""] + quoted + [""])
