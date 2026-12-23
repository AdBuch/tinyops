"""Universum im Lauf: `tinyops-env` (2026.52.3, Endspurt A, E27). Fachbereich Universen.

Ein Agent sieht im Lauf mit `tinyops-env`, welches Universum zu seiner Aufgabe gehört: Umsysteme (läuft, gestoppt), Ordner,
Repos mit ihrer Quelle, Ports, ob es nach dem Entwickeln nachgezogen ist. Mit `tinyops-env logs [DIENST]` liest er die letzten
Zeilen der Umsysteme (`docker compose logs`), aber nur auf dem Rechner, auf dem das Universum liegt.

Das Werkzeug liest nur. Anlegen, Starten, Stoppen und Entfernen bleiben bei tinyops (Universen), weil dabei Daten der Umsysteme
verloren gehen können und tinyops den Zustand führt. Es läuft mit den Rechten des Agenten selbst; tinyops gibt ihm nichts dazu,
keine Zugangsdaten und keinen Befehl, den er nicht ohnehin hätte.

Was es zeigt, ist der Stand beim Start des Laufs: tinyops schreibt ihn als `<nr>.universe` in den Ordner des Laufs (lokal direkt,
auf einem Agenten-Rechner mit dem Startskript). Hier stehen nur Regeln und der Text; Daten holt `area_universe`
(Adapter: Datenbank), Schreiben macht `agent_scripts` (Adapter: Dateien, SSH)."""
import re
import time

FILE = "universe"                      # $R/<nr>.universe
NAME_ERE = "^[a-z0-9][a-z0-9-]{1,40}$"            # wie universe.NAME_RE; POSIX ERE und Python re zugleich
SERVICE_ERE = "^[A-Za-z0-9][A-Za-z0-9_.-]{0,62}$"  # Compose-Dienst, nie mit - am Anfang (sonst eine Option)
DEFAULT_TAIL, MAX_TAIL = 200, 2000
MAX_UNIVERSES = 3                      # wie area_universe.MAX_OPEN
MAX_ITEMS = 30                         # Repos und Ports je Universum
_NAME, _SERVICE = re.compile(NAME_ERE), re.compile(SERVICE_ERE)
_CTRL = re.compile(r"[\x00-\x1f\x7f]")


def name_ok(n):
    return isinstance(n, str) and bool(_NAME.match(n)) and "\n" not in n


def service_ok(s):
    return isinstance(s, str) and bool(_SERVICE.match(s)) and "\n" not in s


def tail_ok(n):
    return isinstance(n, int) and not isinstance(n, bool) and 1 <= n <= MAX_TAIL


def _one(v, n=200):
    """Eine Zeile ohne Steuerzeichen; nie mit @ am Anfang (das sind Zeilen für das Skript)."""
    s = " ".join(_CTRL.sub(" ", str(v if v is not None else "")).split())[:n]
    return s[1:].lstrip() if s.startswith("@") else s


def of_task(universes, ticket):
    """Die Universen einer Aufgabe (Schlüssel = Ticket des Laufs), das neueste zuerst, höchstens MAX_UNIVERSES."""
    t = str(ticket or "").strip()
    if not t:
        return []
    mine = [u for u in universes or [] if isinstance(u, dict) and name_ok(u.get("name")) and str(u.get("key") or "") == t]
    return sorted(mine, key=lambda u: -(u.get("created") or 0))[:MAX_UNIVERSES]


def state(u, job=None):
    """Umsysteme: keine, startet, stoppt, fehler, läuft, gestoppt."""
    if not u.get("compose"):
        return "keine"
    j = (job or {}).get("state") or ""
    if j in ("startet", "stoppt", "fehler"):
        return j
    return "läuft" if u.get("up") else "gestoppt"


def _compose(u):
    """Zeile @compose<TAB>Projekt<TAB>Datei für `tinyops-env logs`, oder "" (keine Umsysteme, Pfad mit Steuerzeichen)."""
    path = str(u.get("path") or "")
    if not u.get("compose") or not path or _CTRL.search(path):
        return ""
    return "@compose\ttinyops-%s\t%s/compose.yaml" % (u["name"], path.rstrip("/\\"))


def _follow(view):
    out = []
    for f in (view or [])[:MAX_ITEMS]:
        s = _one(f.get("state"), 40) or "?"
        what = ("bis Lauf %s" % f["run"]) if isinstance(f.get("run"), int) and not isinstance(f.get("run"), bool) else ""
        why = _one(f.get("why"), 160)
        out.append("%s: %s%s%s%s" % (_one(f.get("repo"), 80), s, " " + what if what else "", " (%s)" % why if why else "",
                                     ", aufgegeben" if f.get("gave_up") else ""))
    return out


def text(universes, ticket, jobs=None, follow=None, now=None):
    """Inhalt von <nr>.universe oder "" (kein Universum zur Aufgabe). jobs: {Name: {state}} (Umsysteme fahren gerade),
    follow: {Name: [unifollow.view]}."""
    mine = of_task(universes, ticket)
    if not mine:
        return ""
    when = time.strftime("%d.%m. %H:%M", time.localtime(now or time.time()))
    out = ["Universen der Aufgabe %s, Stand beim Start des Laufs (%s). Anlegen, starten, stoppen und entfernen macht tinyops (Universen)."
           % (_one(ticket, 120), when)]
    for u in mine:
        n = u["name"]
        out.append("")
        out.append("Universum %s%s" % (n, " · " + _one(u.get("title"), 160) if u.get("title") else ""))
        st = state(u, (jobs or {}).get(n))
        out.append("  Umsysteme: %s" % st)
        if u.get("path"):
            out.append("  Ordner: %s" % _one(u["path"], 400))
            out.append("  Ports und Adressen fürs Terminal: source %s" % _one(str(u["path"]).rstrip("/\\") + "/universe.env", 420))
        repos = [(_one(k, 80), _one(v, 80)) for k, v in sorted((u.get("repos") or {}).items())][:MAX_ITEMS] if isinstance(u.get("repos"), dict) else []
        if repos:
            out.append("  Repos: " + ", ".join("%s (%s)" % (k, v) if v else k for k, v in repos))
        ports = [p for p in (u.get("ports") or []) if isinstance(p, dict) and isinstance(p.get("port"), int)][:MAX_ITEMS]
        if ports:
            out.append("  Ports: " + ", ".join("%s %d" % (_one(p.get("name"), 60), p["port"]) for p in ports))
        fl = _follow((follow or {}).get(n))
        if fl:
            out.append("  Nachgezogen: " + "; ".join(fl))
        c = _compose(u)
        if c:
            out.append("  Logs: tinyops-env logs -u %s [DIENST]   (nur auf dem Rechner des Universums)" % n)
            out.append(c)
    return "\n".join(out) + "\n"
