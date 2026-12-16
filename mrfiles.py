"""Review ohne geklontes Repository (2026.51.4, Wunsch vom 16.12.: «auch ohne geklontes Repo möglich, nur über API»).

Fachbereich Review. tinyops holt den Stand des MR über die GitLab-API (nur lesend): die Diffs und die geänderten Dateien im Stand des MR.
Daraus wird ein kleiner Ordner, den der Agent liest:

    MR.diff        alle Änderungen als ein Diff (wie `git diff ziel...mr`)
    CHANGES.txt    je Datei: neu, geändert, umbenannt, gelöscht, mit Grösse
    files/<pfad>   die geänderte Datei im Stand des MR (nicht bei gelöschten, zu grossen oder binären)

Hier nur Auswahl und Verpacken; das Holen kommt als Funktion herein, damit sich das ohne GitLab prüfen lässt.
"""
import base64
import io
import tarfile

MAX_FILES = 80
MAX_FILE = 400_000
MAX_TOTAL = 3_000_000
MAX_DIFF = 2_000_000


def allowed(path, paths):
    """Nur freigegebene Pfade (cloud_paths beim Export-Modus); ohne Liste alles."""
    if not paths:
        return True
    p = path.strip("/")
    return any(p == x.strip("/") or p.startswith(x.strip("/") + "/") for x in paths if x.strip("/"))


def status(c):
    if c.get("new_file"):
        return "neu"
    if c.get("deleted_file"):
        return "gelöscht"
    if c.get("renamed_file"):
        return "umbenannt von %s" % c.get("old_path")
    return "geändert"


def build(changes, fetch, paths=()):
    """changes: Liste aus GitLab (old_path, new_path, diff, new_file, deleted_file, renamed_file). fetch(path) -> bytes oder None.
    Gibt (tar.gz als bytes, Übersicht) zurück. Übersicht: files, skipped (Pfad, Grund), diff_bytes, hidden (nicht freigegeben)."""
    keep = [c for c in changes if allowed(c.get("new_path") or c.get("old_path") or "", paths)]
    hidden = len(changes) - len(keep)
    diff, lines, total, files, skipped = [], [], 0, {}, []
    for c in keep:
        new, old = c.get("new_path") or c.get("old_path") or "", c.get("old_path") or c.get("new_path") or ""
        diff.append("diff --git a/%s b/%s\n--- %s\n+++ %s\n%s" % (old, new, "/dev/null" if c.get("new_file") else "a/" + old,
                                                               "/dev/null" if c.get("deleted_file") else "b/" + new, (c.get("diff") or "").rstrip("\n") + "\n"))
        lines.append("%-10s %s" % (status(c).split(" ")[0], new + ("  (" + status(c) + ")" if c.get("renamed_file") else "")))
        if c.get("deleted_file"):
            continue
        if ".." in new.split("/") or new.startswith("/"):
            skipped.append((new, "Pfad ausserhalb des Repositorys"))
            continue
        if len(files) >= MAX_FILES:
            skipped.append((new, "mehr als %d Dateien" % MAX_FILES))
            continue
        data = fetch(new)
        if data is None:
            skipped.append((new, "nicht lesbar"))
        elif b"\0" in data[:8000]:
            skipped.append((new, "binär"))
        elif len(data) > MAX_FILE:
            skipped.append((new, "grösser als %d kB" % (MAX_FILE // 1000)))
        elif total + len(data) > MAX_TOTAL:
            skipped.append((new, "Gesamtgrösse erreicht"))
        else:
            files[new] = data
            total += len(data)
    d = "".join(diff).encode("utf-8")
    if len(d) > MAX_DIFF:
        d = d[:MAX_DIFF] + "\n[... von tinyops gekürzt: Diff grösser als 2 MB, die Dateien unter files/ sind vollständig]\n".encode("utf-8")
    lines += ["", "Nicht unter files/: " + ", ".join("%s (%s)" % s for s in skipped)] if skipped else []
    if hidden:
        lines += ["", "%d weitere Dateien liegen ausserhalb der freigegebenen Pfade und fehlen hier." % hidden]
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tf:
        for name, data in [("MR.diff", d), ("CHANGES.txt", ("\n".join(lines) + "\n").encode("utf-8"))] + [("files/" + k, v) for k, v in files.items()]:
            if ".." in name.split("/") or name.startswith("/"):
                continue
            ti = tarfile.TarInfo(name)
            ti.size, ti.mode, ti.mtime = len(data), 0o644, 0
            tf.addfile(ti, io.BytesIO(data))
    return buf.getvalue(), {"files": len(files), "changed": len(keep), "skipped": skipped, "diff_bytes": len(d), "hidden": hidden}


def b64(blob):
    """Für das Start-Skript: Base64 in Zeilen zu 76 Zeichen (Heredoc)."""
    s = base64.b64encode(blob).decode("ascii")
    return "\n".join(s[i:i + 76] for i in range(0, len(s), 76))
