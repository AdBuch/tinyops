"""Oberfläche zusammensetzen (0.39). Ohne Build-Schritt: static/index.html hat zwei Platzhalter, dort setzt der Server
static/app.css und die Dateien aus static/js in fester Reihenfolge ein. Das Ergebnis ist eine Seite mit einem Skript,
genau wie bis 0.38. So bleibt das Verhalten gleich (Funktionen sind im ganzen Skript bekannt), und die Quelle ist trotzdem
nach Ansichten getrennt.

Seit 0.49 kommen nach app.css die Dateien aus static/css (CSS_PARTS), und im Kopf steht ein kleines Skript, das die gewählte
Darstellung setzt, bevor die Seite gezeichnet wird (sonst blitzt sie einmal hell auf).

Reihenfolge: Bausteine zuerst, «boot» als letztes. Eine neue Datei in static/js muss hier stehen (tests/test_v39.py)."""
from pathlib import Path

PARTS = ("core", "help", "lists", "board", "agents", "runpanel", "time", "qa", "roadmap", "shell", "settings", "update", "pair",
         "focus", "dashboard", "cmdbar", "live", "detail", "test", "review", "rvteam", "voice", "branch", "session", "workspaces", "worktrees", "universes", "newbranch", "theme", "weiche", "stages", "extern", "branchmap", "reviews", "diff", "testenv", "mobil", "ux", "boot")
CSS_PARTS = ("universes", "roadmap", "theme", "weiche", "rail", "reviews", "screens", "mobil")          # 0.49: static/css/<name>.css nach app.css, in dieser Reihenfolge
CSS_MARK, JS_MARK = "<!-- tinyops:css -->", "<!-- tinyops:js -->"


def script(base):
    """Das ganze Skript, wie es im Browser läuft."""
    js = Path(base) / "static" / "js"
    return "".join((js / ("%s.js" % p)).read_text(encoding="utf-8") for p in PARTS)


def page(base):
    """Die fertige Seite als Text."""
    st = Path(base) / "static"
    html = (st / "index.html").read_text(encoding="utf-8")
    if CSS_MARK not in html or JS_MARK not in html:
        raise ValueError("static/index.html: Platzhalter für CSS oder Skript fehlt")
    css = (st / "app.css").read_text(encoding="utf-8") + "".join((st / "css" / ("%s.css" % p)).read_text(encoding="utf-8") for p in CSS_PARTS)
    return html.replace(CSS_MARK, "<style>\n" + css + "</style>", 1).replace(JS_MARK, "<script>\n" + script(base) + "</script>", 1)


def source(base):
    """Alles, was zur Oberfläche gehört, für Tests, die nach Texten suchen."""
    return page(base)
