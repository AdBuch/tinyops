#!/usr/bin/env python3
"""Release-Prüfung (2026.49.4): alles, was vor einem Release stimmen muss, in einem Befehl. Für Menschen und für die Pipeline.

    python3 tools/release.py next            # nächste Versionsnummer (Jahr.KW.Laufnummer, E18)
    python3 tools/release.py check           # Version, Changelog, Prüfliste, private Namen
    python3 tools/release.py check --full    # dazu alle Tests und der Selbsttest (wie CI)

Private Namen: aus der Umgebungsvariable TINYOPS_FORBIDDEN (durch Komma getrennt; in CI ein GitHub-Secret) oder --names DATEI
(eine Zeile je Name, ausserhalb des Repos). Die Liste selbst gehört nie ins Repo: es ist öffentlich.
"""
import argparse
import datetime
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CALVER = re.compile(r"^(\d{4})\.([1-9]\d?)\.([1-9]\d*)$")
MAX_HAND, MAX_HAND_RELEASE = 59, 6


def version():
    m = re.search(r'^VERSION = "([^"]+)"', (ROOT / "server.py").read_text(encoding="utf-8"), re.M)
    return m.group(1) if m else ""


def next_version(cur, today=None):
    y, w, _ = (today or datetime.date.today()).isocalendar()
    m = CALVER.match(cur or "")
    n = int(m.group(3)) + 1 if m and (int(m.group(1)), int(m.group(2))) == (y, w) else 1
    return "%d.%d.%d" % (y, w, n)


def tracked_files():
    r = subprocess.run(["git", "-C", str(ROOT), "ls-files"], capture_output=True, text=True)
    return [ROOT / f for f in r.stdout.splitlines() if f] if r.returncode == 0 else [p for p in ROOT.rglob("*") if p.is_file() and ".git" not in p.parts]


def forbidden(names_file=None):
    names = [x.strip() for x in os.environ.get("TINYOPS_FORBIDDEN", "").split(",") if x.strip()]
    if names_file:
        names += [x.strip() for x in Path(names_file).read_text(encoding="utf-8").splitlines() if x.strip() and not x.startswith("#")]
    return names


def check(names_file=None, full=False):
    sys.path.insert(0, str(ROOT))
    import qa
    problems, notes = [], []
    v = version()
    m = CALVER.match(v)
    if not m:
        problems.append("VERSION %r ist nicht Jahr.KW.Laufnummer (z. B. 2026.50.1, ohne führende Null)." % v)
    else:
        y, w = int(m.group(1)), int(m.group(2))
        try:
            datetime.date.fromisocalendar(y, w, 1)
        except ValueError:
            problems.append("KW %d gibt es %d nicht." % (w, y))
    ch = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    sec = re.search(r"^## \[%s\]\n(.*?)(?=^## \[)" % re.escape(v), ch, re.M | re.S)
    if not sec:
        problems.append("CHANGELOG.md: Abschnitt «## [%s]» fehlt." % v)
    elif not re.search(r"^### ", sec.group(1), re.M):
        problems.append("CHANGELOG.md: Abschnitt %s ohne «### Neu/Geändert/Behoben/…»." % v)
    secs = qa.parse_checklist((ROOT / "QA-CHECKLIST.md").read_text(encoding="utf-8"))
    mine = [s for s in secs if s["version"] == v]
    if not mine:
        problems.append("QA-CHECKLIST.md: Abschnitt «## %s» fehlt." % v)
    else:
        hand = [i for i in mine[0]["items"] if not i["auto"]]
        if len(hand) > MAX_HAND_RELEASE:
            problems.append("QA-CHECKLIST.md: %d Punkte von Hand in %s, höchstens %d." % (len(hand), v, MAX_HAND_RELEASE))
    total = sum(1 for s in secs for i in s["items"] if not i["auto"])
    if total > MAX_HAND:
        problems.append("QA-CHECKLIST.md: %d Punkte von Hand, höchstens %d. Alte Punkte zusammenlegen." % (total, MAX_HAND))
    notes.append("Prüfliste: %d Punkte von Hand" % total)
    names = forbidden(names_file)
    if names:
        rx = re.compile("|".join(re.escape(n) for n in names), re.I)
        hits = []
        for f in tracked_files():
            try:
                if rx.search(f.read_text(encoding="utf-8", errors="ignore")):
                    hits.append(str(f.relative_to(ROOT)))
            except OSError:
                pass
        if hits:
            problems.append("Private Namen in: %s" % ", ".join(hits[:10]))      # welcher Name, sagt die Ausgabe absichtlich nicht
        notes.append("private Namen: %d geprüft" % len(names))
    else:
        notes.append("private Namen: keine Liste (TINYOPS_FORBIDDEN oder --names), nicht geprüft")
    if full:
        env = dict(os.environ, TINYOPS_NO_WATCHDOG="1")
        r = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", ".", "-p", "test_*.py"], cwd=ROOT / "tests", env=env,
                           capture_output=True, text=True)
        last = (r.stderr.strip().splitlines() or ["?"])[-3:]
        (problems if r.returncode else notes).append("Tests: %s" % " ".join(last))
        import tempfile
        with tempfile.TemporaryDirectory() as home:
            r = subprocess.run([sys.executable, "server.py", "--selftest"], cwd=ROOT, env=dict(env, TINYOPS_HOME=home), capture_output=True, text=True)
        (problems if r.returncode else notes).append("Selbsttest: %s" % ((r.stdout + r.stderr).strip().splitlines() or ["?"])[-1])
    return v, problems, notes


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=("next", "check"))
    ap.add_argument("--full", action="store_true", help="dazu alle Tests und den Selbsttest")
    ap.add_argument("--names", help="Datei mit privaten Namen (ausserhalb des Repos)")
    a = ap.parse_args(argv)
    if a.cmd == "next":
        print(next_version(version()))
        return 0
    v, problems, notes = check(a.names, a.full)
    for n in notes:
        print("  ok   %s" % n)
    for p in problems:
        print("  FEHLT %s" % p)
    print(("Release %s bereit." % v) if not problems else ("Release %s nicht bereit (%d Punkte)." % (v, len(problems))))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
