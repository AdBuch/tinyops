"""Universum im Lauf: `tinyops-env` (2026.52.3, Endspurt A, E27). Fachbereich Universen.

Ein Agent sieht im Lauf mit `tinyops-env`, welches Universum zu seiner Aufgabe gehört: Umsysteme (läuft, gestoppt), Ordner,
Repos mit ihrer Quelle, Ports, ob es nach dem Entwickeln nachgezogen ist. Mit `tinyops-env logs [DIENST]` liest er die letzten
Zeilen der Umsysteme (`docker compose logs`), aber nur auf dem Rechner, auf dem das Universum liegt.

Das Werkzeug liest nur, ausser `tinyops-env starten` (2026.52.4, unten) und `tinyops-env anlegen` (2026.53.3, Regeln in unicreate):
darum bittet der Agent, tinyops startet oder legt an. Stoppen, Entfernen und Bearbeiten bleiben bei tinyops (Universen), weil dabei
Daten der Umsysteme verloren gehen können und tinyops den Zustand führt. Es läuft mit den Rechten des Agenten selbst; tinyops gibt ihm nichts dazu,
keine Zugangsdaten und keinen Befehl, den er nicht ohnehin hätte.

Was es zeigt, ist der Stand beim Start des Laufs: tinyops schreibt ihn als `<nr>.universe` in den Ordner des Laufs (lokal direkt,
auf einem Agenten-Rechner mit dem Startskript). Hier stehen nur Regeln und der Text; Daten holt `area_universe`
(Adapter: Datenbank), Schreiben macht `agent_scripts` (Adapter: Dateien, SSH)."""
import json
import re
import time

import unicreate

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
    out = ["Universen der Aufgabe %s, Stand beim Start des Laufs (%s). Starten: tinyops-env starten. Stoppen und entfernen macht tinyops (Universen)."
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


# ------------------------------------------------------------------ 2026.52.4: `tinyops-env starten` (Endspurt A, sechster Teil, E27)
# Ein Agent auf dem Rechner von tinyops bittet, die Umsysteme des Universums seiner Aufgabe zu starten. Das Skript schreibt die
# Bitte als $R/<nr>.envreq, tinyops (Wächter, alle 30 s) startet wie «Starten» unter Universen und antwortet in $R/<nr>.envres.<K>.
# Nur starten: Stoppen und Entfernen fahren mit `down -v` und löschen die Daten der Umsysteme, sie bleiben bei dir.
# Hier stehen nur die Regeln; Lesen und Schreiben der Dateien macht agent_scripts, Starten area_universe (Adapter).
LOCAL = "envlocal"                     # $R/<nr>.envlocal: nur bei Agenten auf dem Rechner von tinyops (2026.53.3, für anlegen)
REQ = "envreq"                         # $R/<nr>.envreq: die letzte Bitte, ein JSON-Objekt
RES = "envres"                         # $R/<nr>.envres.<K>: Antwort auf Bitte K, erste Zeile ok|abgelehnt|fehler
KV = "unienv.starten"                  # Stand je Lauf in kv: {Lauf: {done, starts, creates, pending}} (Name des Schlüssels bleibt)
ACTIONS = ("starten", unicreate.ACTION)
MAX_ID = 999
MAX_STARTS = 3                         # je Lauf; danach entscheidest du (gegen eine Schleife aus Start und Fehler)
WAIT_MAX = 1200                        # Sekunden; so lange wartet tinyops auf «läuft», dann gilt die Bitte als fehlgeschlagen
STATES = ("ok", "abgelehnt", "fehler")


def parse_request(raw):
    """$R/<nr>.envreq → {id, action, universe, reason} oder None (leer, kaputt, unbekannte Aktion, ungültiger Name)."""
    try:
        d = json.loads(str(raw or "")[:4000])
    except ValueError:
        return None
    if not isinstance(d, dict):
        return None
    k, act, name = d.get("id"), d.get("action"), d.get("universe") or ""
    if not isinstance(k, int) or isinstance(k, bool) or not 1 <= k <= MAX_ID or act not in ACTIONS:
        return None
    if name and not name_ok(name):
        return None
    out = {"id": k, "action": act, "universe": name, "reason": _one(d.get("reason"), 300)}
    if act == unicreate.ACTION:                         # 2026.53.3: welche Vorlage (leer: die einzige)
        v = d.get("variant") or ""
        if v and not unicreate.variant_ok(v):
            return None
        out["variant"] = v
    return out


def load(raw):
    """Stand aus kv; Kaputtes zählt als leer."""
    try:
        d = json.loads(raw or "{}")
    except (TypeError, ValueError):
        return {}
    return {str(k): v for k, v in d.items() if isinstance(v, dict)} if isinstance(d, dict) else {}


def pick(mine, name):
    """Welches Universum gemeint ist: mit Namen genau dieses, ohne Namen das neueste mit Umsystemen. (Universum, Grund)."""
    if name:
        u = next((x for x in mine if x.get("name") == name), None)
        if not u:
            return None, "Das Universum %s gehört nicht zu dieser Aufgabe (oder es gibt es nicht mehr)." % name
    else:
        u = next((x for x in mine if x.get("compose")), None) or (mine[0] if mine else None)
        if not u:
            return None, "Zu dieser Aufgabe gibt es kein Universum. Anlegen: tinyops-env anlegen."
    if not u.get("compose"):
        return None, "Das Universum %s hat keine Umsysteme; es gibt nichts zu starten." % u["name"]
    return u, ""


def _reply(k, st, msg):
    return (k, "%s\n%s\n" % (st, _one(msg, 600)))


def step(req, entry, mine, jobs, now=None, local=False):
    """Ein Schritt für einen Lauf. req: parse_request (oder None), entry: Stand dieses Laufs, mine: of_task, jobs: {Name: {state}},
    local: läuft der Agent auf dem Rechner von tinyops (dort liegt das Universum)? Nur dann darf er um einen Start bitten.
    → (neuer Stand, Antwort (K, Text) oder None, Name des zu startenden Universums oder None). Ohne App, Dateien, docker.
    Wer startet, speichert den neuen Stand (mit «pending» und dem Start im Zähler) vor dem Aufruf von docker (Review vom 27.12.)."""
    now = time.time() if now is None else now
    e = _base(entry)
    un = (entry or {}).get("unsent")
    if isinstance(un, list) and len(un) == 2 and isinstance(un[0], int) and isinstance(un[1], str):
        e["unsent"] = un                  # Review vom 27.12. (3. Runde): eine festgehaltene Antwort geht raus, bevor etwas anderes passiert
        return e, (un[0], un[1]), None
    p = (entry or {}).get("pending")
    if isinstance(p, dict) and isinstance(p.get("id"), int):
        u = next((x for x in mine if x.get("name") == p.get("name")), None)
        j = ((jobs or {}).get(p.get("name")) or {}).get("state") or ""
        # Der Auftrag (jobs) zählt zuerst: «läuft» steht dort einen Moment vor dem Eintrag im Universum (area_universe._uni_compose)
        st = "weg" if not u else ("läuft" if j == "läuft" else state(u, (jobs or {}).get(p.get("name"))))
        since = p.get("since") if isinstance(p.get("since"), (int, float)) and not isinstance(p.get("since"), bool) else now
        rep = None
        if st == "läuft":
            rep = _reply(p["id"], "ok", "Universum %s: Umsysteme laufen. Ports und Adressen: tinyops-env zeigt sie (Stand beim Start), "
                                        "fürs Terminal source <Ordner>/universe.env." % p.get("name"))
        elif st in ("startet", "stoppt") and now - since <= WAIT_MAX:
            e["pending"] = p
        elif st in ("startet", "stoppt"):
            rep = _reply(p["id"], "fehler", "Universum %s: nach %d Minuten noch nicht gestartet. In tinyops unter Universen nachsehen."
                         % (p.get("name"), WAIT_MAX // 60))
        else:
            why = {"weg": "gibt es nicht mehr", "fehler": "Start fehlgeschlagen", "gestoppt": "ist wieder gestoppt"}.get(st, st)
            rep = _reply(p["id"], "fehler", "Universum %s: %s. Was docker gemeldet hat, steht in tinyops unter Universen; "
                                            "tinyops-env logs zeigt die Logs der Umsysteme." % (p.get("name"), why))
        if rep:
            e["done"] = max(e["done"], p["id"])
        return e, rep, None
    if not req or req["id"] <= e["done"] or req.get("action") != "starten":
        return e, None, None
    k = req["id"]
    if not local:
        e["done"] = k
        return e, _reply(k, "abgelehnt", "Starten geht nur für Agenten auf dem Rechner von tinyops; frag mit tinyops-ask."), None
    u, why = pick(mine, req["universe"])
    st = state(u, (jobs or {}).get(u["name"])) if u else ""
    start, rep = None, None
    if not u:
        rep = _reply(k, "abgelehnt", why)
    elif st == "läuft":
        rep = _reply(k, "ok", "Universum %s: Umsysteme laufen schon." % u["name"])
    elif st in ("startet", "stoppt"):
        rep = _reply(k, "abgelehnt", "Universum %s %s gerade. In einer Minute nochmals." % (u["name"], "startet" if st == "startet" else "stoppt"))
    elif e["starts"] >= MAX_STARTS:
        rep = _reply(k, "abgelehnt", "Schon %d Starts in diesem Lauf. Weitere entscheidet der Mensch; frag mit tinyops-ask." % MAX_STARTS)
    else:
        start = u["name"]
        e["starts"] += 1
        e["pending"] = {"id": k, "name": start, "since": now}
    if rep:
        e["done"] = k
    return e, rep, start


def _base(entry):
    e = {"done": int((entry or {}).get("done") or 0), "starts": int((entry or {}).get("starts") or 0)}
    if (entry or {}).get("creates"):
        e["creates"] = int(entry["creates"])           # 2026.53.3: Anlegen je Lauf (unicreate.MAX_CREATES)
    return e


def handle(req, entry, mine, jobs, ctx=None, now=None, local=False):
    """2026.53.3: ein Schritt für einen Lauf, Starten und Anlegen. ctx: {ticket, variants, have (Namen aller Universen), max}.
    → (neuer Stand, Antwort (K, Text) oder None, Auftrag oder None). Auftrag: ("starten", Name), ("anlegen", Plan) oder ("zeigen", None),
    wenn das Universum angelegt ist und $R/<nr>.universe vor der Antwort neu geschrieben werden soll. Ohne App, Dateien, docker."""
    now = time.time() if now is None else now
    ctx = ctx or {}
    un, p = (entry or {}).get("unsent"), (entry or {}).get("pending")
    if not un and isinstance(p, dict) and isinstance(p.get("id"), int) and p.get("action") == unicreate.ACTION:
        e, rep = unicreate.resolve(p, _base(entry), mine, jobs, now)
        return e, rep, (("zeigen", None) if rep and rep[1].startswith("ok\n") else None)
    if not un and not (isinstance(p, dict) and isinstance(p.get("id"), int)) and req and req.get("action") == unicreate.ACTION and req["id"] > _base(entry)["done"]:
        e, rep, plan = unicreate.accept(dict(req, ticket=ctx.get("ticket") or ""), _base(entry), mine, ctx.get("variants"), ctx.get("have"),
                                        int(ctx.get("max") or MAX_UNIVERSES), local, now, jobs=jobs)
        return e, rep, (("anlegen", plan) if plan else None)
    e, rep, start = step(req, entry, mine, jobs, now=now, local=local)
    return e, rep, (("starten", start) if start else None)


def start_failed(entry, why):
    """Der Start liess sich gar nicht auslösen (z. B. fährt gerade): sicherer Fehlschlag, Antwort sofort."""
    e = dict(entry or {})
    p = e.pop("pending", None) or {}
    k = int(p.get("id") or 0)
    if not k:
        return e, None
    rep = _reply(k, "fehler", "Universum %s nicht gestartet: %s" % (p.get("name"), why))
    e["done"] = max(int(e.get("done") or 0), k)
    e["starts"] = max(0, int(e.get("starts") or 0) - 1)       # nichts gestartet: zählt nicht
    e["unsent"] = [rep[0], rep[1]]        # bis die Antwort geschrieben ist (sent); ein Neustart dazwischen verliert sie nicht
    return e, rep


def sent(entry):
    """Die Antwort ist geschrieben: nicht mehr festhalten."""
    e = dict(entry or {})
    e.pop("unsent", None)
    return e
