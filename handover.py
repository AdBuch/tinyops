"""Übergabe zwischen Agenten (2026.53.5, Wunsch vom 29.12.): wer darf was, in welchem Arbeitsbaum, und welcher Stand geht weiter.

Fachbereich Agentenläufe, nur Regeln, ohne App. Der Vertrag:
* Schreiben darf nur der Entwickler (und der Tester für Tests), jeder auf seinem eigenen Branch `agent/…` in seinem eigenen Worktree.
* Planer und Reviewer lesen. Jeder Reviewer hat einen eigenen Arbeitsordner; was dort entsteht, übernimmt der Ablauf nie.
* Weitergegeben wird nur, was committet ist. Der Nächste startet auf genau diesem Branch und mindestens diesem Commit; fehlt er an
  seinem Ort, startet nichts (früher prüfte er dann still den HEAD des Ordners).
* Auf den Feature-Branch kommt etwas nur durch dich («Übernehmen in …»)."""

READ = ("plan", "review", "coordinate")      # 2026.53.10: der Koordinator ändert keinen Code (E27)
WORKSPACE_LINES = {
    "worktree": "Du arbeitest in einem eigenen Worktree auf dem Branch agent/<key>-<nr> (abgezweigt von {branch}). Committe dort; {pusher}.",
    "read": "Du arbeitest in einem eigenen Worktree nur zum Lesen, auf dem Stand von {branch}. Was du darin änderst, übernimmt niemand; nichts committen, nichts pushen.",
    "export": "Du siehst nur einen Ausschnitt des Repositorys: {paths}. Ändere nur Dateien darin. tinyops übernimmt die Änderungen nach Prüfung als Branch.",
    "shared": "Arbeite im aktuellen Repository. Lege den Branch an, falls er fehlt (vom Hauptbranch aus), und arbeite nur dort.",
}


def newest(run):
    """Jüngster Commit eines Laufs (kurz) oder ''. Der Bericht nennt die Commits jüngste zuerst."""
    c = ((run or {}).get("result") or {}).get("commits") or []
    return c[0].get("sha") or "" if c else ""


def need(parent, phase, branch):
    """Was am Ort des nächsten Laufs vorhanden sein muss: {branch, sha} oder None. parent: run_view-ähnlich (result gelesen).
    Der Commit zählt nur auf dem Agent-Branch selbst; hast du den Stand übernommen, kann er dort anders heissen."""
    if phase not in ("review", "test") or not parent or not branch:
        return None
    return {"branch": branch, "sha": newest(parent) if branch == (parent.get("out_branch") or "") else ""}


def unready(run):
    """Warum ein fertiger Entwickeln-Lauf noch nicht weitergehen kann, sonst ''. run: norm() des Ablaufs."""
    n = int(run.get("dirty") or 0)
    if run.get("mode") != "worktree" or not n:
        return ""
    return "%d %s nicht committet" % (n, "Datei ist" if n == 1 else "Dateien sind")


def team_problem(mode):
    """Warum ein Agent mit dieser Arbeitsweise nicht neben anderen prüfen kann, sonst ''."""
    return "arbeitet im gemeinsamen Ordner. Mehrere Reviewer brauchen je einen eigenen Worktree (Einstellungen → Agenten)." if mode == "shared" else ""


COMMIT_NOTE = ("In deinem Worktree liegt noch etwas, das nicht committet ist. Reviewer und Tester sehen nur Commits. Sieh mit `git status` nach: "
               "Was zur Aufgabe gehört, committe; Erzeugtes und Temporäres lösch oder nimm in .gitignore auf. Ändere sonst nichts.")


def tree(v):
    """Zeile der Übersicht «Wer arbeitet wo» für einen Lauf (run_view)."""
    phase, mode, res, mr = v.get("phase") or "develop", v.get("mode") or "", v.get("result") or {}, v.get("mr") or {}
    reads, dirty, commits = phase in READ, int(res.get("dirty") or 0), len(res.get("commits") or [])
    place = {"worktree": "eigener Worktree", "export": "Ausschnitt mit freigegebenen Pfaden", "api": "nur Diff und geänderte Dateien, ohne Git",
             "shared": "gemeinsamer Ordner"}.get(mode, "noch nicht gestartet")
    out = {"access": "liest" if reads else "schreibt", "place": place, "branch": "" if reads or mode in ("api", "shared") else v.get("out_branch") or "",
           "from": "MR !%s" % mr["iid"] if mr.get("iid") else v.get("branch") or "", "of": str(v.get("parent") or ""),
           "sha": (mr.get("sha") or "")[:8] or newest(v)[:8], "commits": 0 if reads else commits, "warn": ""}
    if v.get("status") in ("läuft", "zugewiesen"):
        return out
    if mode == "shared":
        out["warn"] = "nicht getrennt: arbeitet direkt im Ordner"
    elif reads and mode == "worktree" and commits and not mr:
        out["warn"] = "hat trotz Leseauftrag committet; bleibt auf seinem Branch und geht nicht weiter"
    elif reads and mode == "worktree" and dirty:
        out["warn"] = "%d geänderte Dateien in seinem Ordner (z. B. vom Bauen); gehen nicht weiter" % dirty
    elif not reads and mode == "worktree" and dirty:
        out["warn"] = "%d nicht committet: der nächste Agent sieht es nicht" % dirty
    return out
