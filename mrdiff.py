"""Änderungen eines MR oder PR zum Ansehen in tinyops (2026.53.1), ohne geklontes Repository.

Fachbereich Review. Aus den Diffs von GitLab oder GitHub werden Dateien mit Abschnitten und Zeilen, je Zeile mit der Nummer in der alten
und in der neuen Fassung. Das Holen kommt als Funktion herein. Es wird nichts gespeichert; der Inhalt geht nur an die Ansicht."""
import re

MAX_FILES = 400
MAX_LINES = 4000              # je Datei
MAX_TOTAL = 30000             # je MR
HUNK = re.compile(r"^@@ -(\d+)(?:,\d+)? \+(\d+)(?:,\d+)? @@ ?(.*)$")


class Moving(Exception):
    """Der MR ändert sich während des Abrufs."""


def stable(head, changes):
    """(Commit, Änderungen) desselben Stands: Commit vor und nach dem Abruf lesen, bei neuen Commits dazwischen einmal neu holen."""
    for _ in range(2):
        before = head()
        rows = changes()
        if before and before == head():
            return before, rows
    raise Moving()


def from_github(files):
    """GitHub (`/pulls/N/files`) in die Form von GitLab."""
    out = []
    for f in files:
        st, new = f.get("status"), f.get("filename") or ""
        out.append({"new_path": new, "old_path": f.get("previous_filename") or new, "diff": f.get("patch") or "", "new_file": st == "added",
                    "deleted_file": st == "removed", "renamed_file": st == "renamed", "too_large": "patch" not in f and bool(f.get("changes"))})
    return out


def hunks(diff, limit):
    """(Abschnitte, neu, entfernt, gekürzt). Zeile: [Art, alte Nummer, neue Nummer, Text]; Art «+», «-», « » oder «\\» (Hinweis)."""
    out, add, rem, n, cut = [], 0, 0, 0, False
    old = new = 0
    rows = (diff or "").split("\n")
    if rows and rows[-1] == "":
        rows.pop()
    for ln in rows:
        m = HUNK.match(ln)
        if m:
            old, new = int(m.group(1)), int(m.group(2))
            if not cut:
                out.append({"old": old, "new": new, "head": m.group(3), "lines": []})
            continue
        if not out:
            continue
        kind, text = ln[:1] or " ", ln[1:]
        if kind == "+":
            row, new, add = ["+", 0, new, text], new + 1, add + 1
        elif kind == "-":
            row, old, rem = ["-", old, 0, text], old + 1, rem + 1
        elif kind == "\\":
            row = ["\\", 0, 0, text.strip()]
        else:
            row, old, new = [" ", old, new, text], old + 1, new + 1
        if n >= limit:
            cut = True
            continue
        out[-1]["lines"].append(row)
        n += 1
    return out, add, rem, cut


def parse(changes):
    """Alle Dateien des MR. `note` sagt, warum eine Datei keinen (ganzen) Diff zeigt; nichts fehlt stillschweigend."""
    files, left = [], MAX_TOTAL
    for c in changes[:MAX_FILES]:
        new, old = c.get("new_path") or c.get("old_path") or "", c.get("old_path") or c.get("new_path") or ""
        status = "neu" if c.get("new_file") else "gelöscht" if c.get("deleted_file") else "umbenannt" if c.get("renamed_file") else "geändert"
        hs, add, rem, cut = hunks(c.get("diff"), min(MAX_LINES, left))
        left -= sum(len(h["lines"]) for h in hs)
        note = ""
        if cut:
            note = "Gekürzt: der Rest dieser Datei steht nur im MR."
        elif c.get("too_large") or c.get("collapsed") and not hs:
            note = "Zu gross: der Diff dieser Datei steht nur im MR."
        elif not hs:
            note = "Nur umbenannt." if status == "umbenannt" else "Kein Text-Diff (binär, leer oder nur Rechte geändert)."
        files.append({"path": new, "old": old if old != new else "", "status": status, "add": add, "del": rem, "hunks": hs, "note": note})
    return {"files": files, "add": sum(f["add"] for f in files), "del": sum(f["del"] for f in files), "more": max(0, len(changes) - MAX_FILES)}
