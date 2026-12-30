"""HTTP-Schicht von tinyops (0.37 aus server.py gelöst): Zugang (Host, Token, gekoppelte Geräte), Routen, Antworten."""
import hashlib
import hmac
import json
import os
import re
import secrets as pysecrets
import time
import urllib.parse
from html import escape as html_escape
from http.server import BaseHTTPRequestHandler

import apicalls
import devices
import voice
import qr
import ui
import secretstore as store
import listen
import settings
import timesheet
import tlog
from common import LOOPBACK, UserError, _stored
from secretstore import scrub

log = tlog.get("app")
hlog = tlog.get("http")
alog = tlog.get("access")


def _eq(a, b):
    return hmac.compare_digest(str(a).encode("utf-8"), str(b).encode("utf-8"))


class _Cfg:
    """Liest immer die aktuelle Config der App (sie ändert sich, wenn Einstellungen gespeichert werden)."""

    def __init__(self, app):
        self._app = app

    def __getitem__(self, k):
        return self._app.cfg[k]

    def get(self, k, d=None):
        return self._app.cfg.get(k, d)


PUBLIC_GET = ("/manifest.webmanifest", "/sw.js", "/pair", "/icon.svg", "/icon-192.png", "/icon-512.png", "/icon-maskable.png",
              "/fonts/Zuricc-Regular.woff2", "/fonts/Zuricc-Bold.woff2", "/fonts/Zuricc-Black.woff2", "/fonts/ZuriccDisplay-Black.woff2")   # 0.49: Darstellung «Bahnhof» (OFL)


# ---------------------------------------------------------------- Routen
class Resp:
    """Antwort, die nicht einfach JSON mit 200 ist (Seite, Datei, anderer Status)."""
    __slots__ = ("code", "body", "ctype", "headers")

    def __init__(self, code, body, ctype="application/json", headers=None):
        self.code, self.body, self.ctype, self.headers = code, body, ctype, headers


class Req:
    """Was eine Route von der Anfrage braucht: Körper (JSON) und Parameter."""

    def __init__(self, handler, method, path, query):
        self._h, self.method, self.path = handler, method, path
        self.query = urllib.parse.parse_qs(query or "")
        self.raw_query = query or ""

    def body(self):
        return self._h._body()

    def raw(self, limit):
        """0.43: Körper als Bytes (Aufnahme fürs Diktieren), nicht JSON."""
        return self._h._raw(limit)

    def other_device(self):
        acc = getattr(self._h, "_access", None)
        return bool(acc and acc.other_device)

    def q(self, k, d=""):
        return (self.query.get(k) or [d])[0]


SETTINGS_TESTS = {"gitlab": ("GitLab", settings.test_gitlab), "jira": ("Jira", settings.test_jira), "helpdesk": ("Helpdesk", settings.test_helpdesk),
                  "sonar": ("Sonar", settings.test_sonar), "github": ("GitHub", settings.test_github), "agent": ("Agent", settings.test_agent),
                  "llm": ("KI", settings.test_llm), "voice": ("Spracherkennung", settings.test_voice), "kube": ("Testen auf dem Agenten-Rechner", settings.test_kube)}


def _m365_callback(app, cfg, r):          # Rückleitung von Microsoft: einfache Seite, dann zurück ins Panel
    ok, msg = app.m365_callback(r.query)
    page = ('<!doctype html><meta charset="utf-8"><title>tinyops</title><body style="font:16px system-ui;padding:40px">'
            '<p>%s</p><p><a href="/#settings">Zurück zu tinyops</a></p><script>setTimeout(()=>location.replace("/#settings"),%d)</script>'
            % (html_escape(msg), 800 if ok else 8000))
    return Resp(200 if ok else 400, page.encode("utf-8"), "text/html")


def _audit_rows(app, cfg, r):
    return {"rows": app.audit_log.rows(target=r.query.get("target") or None, action=r.q("action") or None,
                                       limit=max(1, min(int(r.q("limit") or 200), 2000))),
            "instance": app.audit_log.instance()}


def _audit_export(app, cfg, r):
    body = json.dumps({"exported": time.time(), "instance": app.audit_log.instance(), "verify": app.audit_log.verify(),
                       "rows": app.audit_log.export()}, ensure_ascii=False, indent=1).encode("utf-8")
    return Resp(200, body, "application/json", {"Content-Disposition": 'attachment; filename="tinyops-audit-%s.json"' % time.strftime("%Y%m%d-%H%M")})


def _refresh(app, cfg, r):
    with app.cache_lock:
        app.cache_t = 0.0
    return {"started": app.start_sync(), "sync": app.sync_view()}


def _usage(app, cfg, r):
    v = app.usage_view(fresh="fresh=1" in r.raw_query)
    return {k: v[k] for k in ("enabled", "items", "fetched")}


def _overview(app, cfg, r):
    data = app.overview(wait=False)
    data["ideas"] = app.ideas.list() if app.has("ideas") and app.ideas else []
    data["idea_cap"] = cfg["idea_cap"]
    data["remote"] = r.other_device()               # 2026.53.2: von aussen und schmal zeigt die Seite die Oberfläche fürs Handy
    return data


def _log(app, cfg, r):
    return {"file": str(tlog.log_file(cfg)), "level": cfg["log_level"], "lines": tlog.tail(cfg, int(r.q("n", "200")), r.q("level", "debug"))}


def _idea_add(app, cfg, r):
    app.ideas.add(r.body().get("text"))
    return {"ok": True}


def _prompt(app, cfg, r):
    b = r.body()
    return {"prompt": app.render_prompt(b.get("name"), int(b["project_id"]), int(b["iid"]))}


# Genaue Pfade: (Methode, Pfad) → Funktion(app, cfg, req)
EXACT = {
    ("POST", "/api/links"): lambda app, cfg, r: app.link_ticket(r.body()),
    ("POST", "/api/links/delete"): lambda app, cfg, r: app.unlink_ticket(r.body()),
    ("POST", "/api/ide/open"): lambda app, cfg, r: app.ide_open(r.body()),
    ("POST", "/api/ide/close"): lambda app, cfg, r: app.ide_close(r.body()),
    ("GET", "/api/m365/callback"): _m365_callback,
    ("POST", "/api/groups"): lambda app, cfg, r: app.group_action(r.body()),
    ("GET", "/api/bcs/day"): lambda app, cfg, r: app.bcs_day(r.q("date") or timesheet.today()),
    ("GET", "/api/m365"): lambda app, cfg, r: app.m365_state() or {"enabled": False},
    ("GET", "/api/workspaces"): lambda app, cfg, r: app.workspaces_state("fresh=1" in r.raw_query),
    ("GET", "/api/focus/brief"): lambda app, cfg, r: app.focus_brief(r.q("key"), r.q("title")),     # 0.36: Ziel und Kriterien der Fokus-Aufgabe
    ("GET", "/api/helpdesk/ticket"): lambda app, cfg, r: app.helpdesk_ticket(r.q("key")),
    ("POST", "/api/helpdesk/seen"): lambda app, cfg, r: app.helpdesk_seen(r.body()),
    ("POST", "/api/ux/events"): lambda app, cfg, r: app.ux_events(r.body()),
    ("GET", "/api/ux/report"): lambda app, cfg, r: app.ux_report(r.q("days") or 7),
    ("POST", "/api/ux/wish"): lambda app, cfg, r: app.ux_wish(r.body()),
    ("POST", "/api/ux/clear"): lambda app, cfg, r: app.ux_clear(),
    ("POST", "/api/update/seen"): lambda app, cfg, r: app.update_seen(),
    ("GET", "/api/update/check"): lambda app, cfg, r: app.update_check(force=r.q("force") == "1"),
    ("POST", "/api/update/run"): lambda app, cfg, r: app.update_run(),
    ("POST", "/api/update/service"): lambda app, cfg, r: app.update_service(r.body()),
    ("GET", "/api/update/news"): lambda app, cfg, r: app.update_news(),
    ("GET", "/api/qa"): lambda app, cfg, r: app.qa_view(),
    ("GET", "/api/time/day"): lambda app, cfg, r: app.time_day(r.q("date") or None),
    ("POST", "/api/review/topics"): lambda app, cfg, r: app.review_topics(r.body()),
    ("POST", "/api/review/export"): lambda app, cfg, r: app.review_export(r.body()),
    ("GET", "/api/audit"): _audit_rows,
    ("GET", "/api/audit/verify"): lambda app, cfg, r: app.audit_log.verify(),
    ("GET", "/api/audit/export"): _audit_export,
    ("POST", "/api/ticket/draft"): lambda app, cfg, r: app.ticket_draft(r.body()),
    ("POST", "/api/ticket/create"): lambda app, cfg, r: app.ticket_create(r.body()),
    ("POST", "/api/refresh"): _refresh,
    ("GET", "/api/sonar/report"): lambda app, cfg, r: app.sonar_report(int(r.q("project_id")), r.q("iid") or None, r.q("branch") or None),
    ("POST", "/api/usage/push"): lambda app, cfg, r: app.usage_push(r.body()),
    ("GET", "/api/usage"): _usage,
    ("GET", "/api/crew"): lambda app, cfg, r: {"crew": app.crew_view()},       # 2026.50.2: Rollen je Aufgabe (Weiche)
    ("POST", "/api/crew"): lambda app, cfg, r: app.crew_set(r.body()),
    ("GET", "/api/testenv"): lambda app, cfg, r: app.testenv(r.q("run")),               # 2026.53.8: Testumgebung eines Laufs auf dem Agenten-Rechner
    ("POST", "/api/testenv"): lambda app, cfg, r: app.testenv(r.body().get("run"), str(r.body().get("do") or ""), str(r.body().get("target") or "")),
    ("GET", "/api/testenv/plan"): lambda app, cfg, r: app.testplan(),                       # 2026.53.8: Prompt für die Analyse
    ("POST", "/api/testenv/plan"): lambda app, cfg, r: app.testplan(str(r.body().get("text") or "")),
    ("GET", "/api/ablauf"): lambda app, cfg, r: app.ablauf_view(),                     # 2026.51.3: Ablauf je Aufgabe (Weiche)
    ("POST", "/api/ablauf"): lambda app, cfg, r: app.ablauf_set(r.body()),
    ("GET", "/api/overview"): _overview,
    ("GET", "/api/log"): _log,
    ("POST", "/api/ideas"): _idea_add,
    ("GET", "/api/ideas/triage-prompt"): lambda app, cfg, r: {"prompt": app.triage_prompt()},
    ("POST", "/api/prompt"): _prompt,
    ("POST", "/api/mr/env"): lambda app, cfg, r: app.mr_env(r.body()),          # 0.34: Review-Umgebung für einen MR
    ("POST", "/api/review/start"): lambda app, cfg, r: app.review_start(r.body(), here=not r.other_device()),          # 0.42: ▶ Review starten (Agent auf dem MR)
    ("POST", "/api/review/diff"): lambda app, cfg, r: app.review_diff(r.body()),            # 2026.53.1: Änderungen ansehen, ohne Repository
    ("POST", "/api/review/level"): lambda app, cfg, r: app.review_level(r.body()),          # Senior, Junior, Apprentice je Autor
    ("POST", "/api/review/rate"): lambda app, cfg, r: app.review_rate(r.body()),            # Befund nützlich oder daneben
    ("POST", "/api/review/state"): lambda app, cfg, r: app.review_state(r.body()),
    ("POST", "/api/voice/transcribe"): lambda app, cfg, r: app.voice_transcribe(r.raw(voice.MAX_BYTES), r.q("lang")),   # 0.43: diktieren
    ("GET", "/api/voice/kit"): lambda app, cfg, r: app.voice_kit({"model": r.q("model")}),         # 0.44: eingebautes Whisper
    ("POST", "/api/voice/kit"): lambda app, cfg, r: app.voice_kit(r.body()),
    ("POST", "/api/voice/command"): lambda app, cfg, r: app.voice_command(r.body()),        # Sprachbefehl verstehen, führt nichts aus
    ("POST", "/api/voice/run"): lambda app, cfg, r: app.voice_run(r.body()),                # erst nach deiner Bestätigung
    ("POST", "/api/review/options"): lambda app, cfg, r: app.review_options(r.body()),       # 0.42.1: Agent wählen, Ticket und Ziel
    ("POST", "/api/review/copy"): lambda app, cfg, r: app.review_copy(r.body()),
    ("POST", "/api/review/drafts"): lambda app, cfg, r: app.review_drafts(r.body()),        # E14: nur Entwürfe, nie abschicken
    ("POST", "/api/review/findings"): lambda app, cfg, r: app.review_findings(r.body()),    # 0.44.1: Befunde vor dem Anlegen bearbeiten
    ("GET", "/api/prompts/templates"): lambda app, cfg, r: app.prompt_templates(),            # 0.47: Vorlagen der Phasen
    ("POST", "/api/prompts/template"): lambda app, cfg, r: app.prompt_templates(r.body()),     # 0.47: eigene Fassung speichern/zurücksetzen
    ("GET", "/api/worktrees"): lambda app, cfg, r: app.worktrees(),                          # 0.46: Worktrees je Ort (lesend)
    ("POST", "/api/worktrees/clean"): lambda app, cfg, r: app.worktrees_clean(r.body()),     # 0.46: saubere entfernen, nur am Rechner
    ("GET", "/api/branchmap"): lambda app, cfg, r: app.branch_map(r.q("task"), r.q("fresh") == "1"),        # 2026.51.7: Branch-Karte je Aufgabe (lesend)
    ("GET", "/api/worktrees/closed"): lambda app, cfg, r: app.closed_worktrees(),             # 2026.50.2: was von abgeschlossenen Tickets übrig ist
    ("POST", "/api/worktrees/closed"): lambda app, cfg, r: app.closed_clean(r.body()),        # aufräumen, nur am Rechner
    ("GET", "/api/universes"): lambda app, cfg, r: app.universes(r.q("full") == "1"),                          # 0.49: Universen zum Testen
    ("GET", "/api/universes/template"): lambda app, cfg, r: app.universe_template(r.q("path")),
    ("GET", "/api/universes/prepare"): lambda app, cfg, r: app.universe_prepare(r.q),        # 0.49.1: Dialog mit Branches je Repo
    ("POST", "/api/universes/create"): lambda app, cfg, r: app.universe_create(r.body()),    # nur am Rechner (wie unten)
    ("POST", "/api/universes/update"): lambda app, cfg, r: app.universe_update(r.body()),    # 2026.50.2: Universum bearbeiten, Repos dazunehmen
    ("POST", "/api/universes/variants"): lambda app, cfg, r: app.universe_variants(r.body()),
    ("POST", "/api/universes/fetch"): lambda app, cfg, r: app.universe_fetch(r.body()),
    ("GET", "/api/branch/new"): lambda app, cfg, r: app.branch_new_prepare(r.q),             # 2026.49.9: Branch aus dem Ticket (lesen)
    ("POST", "/api/branch/new"): lambda app, cfg, r: app.branch_new(r.body()),                # nur am Rechner (/api/branch/ unten), pusht nie
    ("GET", "/api/roadmap"): lambda app, cfg, r: app.roadmap(r.q("refresh") == "1"),
    ("POST", "/api/roadmap/answer"): lambda app, cfg, r: app.roadmap_answer(r.body()),         # 2026.49.7: Fragen der Pipeline, auch vom Handy                                # 2026.49.4: Roadmap und Wochenbericht
    ("POST", "/api/roadmap/prio"): lambda app, cfg, r: app.roadmap_save(r.body()),             # auch vom Handy
    ("GET", "/api/feedback/preview"): lambda app, cfg, r: app.feedback_preview(),
    ("POST", "/api/feedback/send"): lambda app, cfg, r: app.feedback_send(),                   # nur am Rechner (unten)
    ("GET", "/api/apicalls"): lambda app, cfg, r: apicalls.view(),                           # 0.42: was tinyops nach aussen aufruft
}

# Aktionen unter einem Präfix: die Aktion ist der letzte Pfadteil. «/api/pools» allein heisst «create».
PREFIX = [
    ("POST", "/api/pools", lambda app, cfg, r, a: app.pool_action(a, r.body())),
    ("POST", "/api/board/", lambda app, cfg, r, a: app.board_action(a, r.body())),
    ("POST", "/api/bcs/", lambda app, cfg, r, a: app.bcs_action(a, r.body())),
    ("POST", "/api/m365/", lambda app, cfg, r, a: app.m365_action(a, r.body())),
    ("POST", "/api/focus/", lambda app, cfg, r, a: app.focus_action(a, r.body())),
    ("POST", "/api/universes/", lambda app, cfg, r, a: app.universe_action(a, r.body())),     # 0.49: up, down, open, remove
    ("POST", "/api/workspaces/", lambda app, cfg, r, a: app.workspaces_action(a, r.body())),
    ("POST", "/api/qa/", lambda app, cfg, r, a: app.qa_action(a, r.body())),
    ("POST", "/api/time/", lambda app, cfg, r, a: app.time_action(a, r.body())),
    ("POST", "/api/flow/", lambda app, cfg, r, a: app.flow_action(a, r.body())),
    ("POST", "/api/agents/", lambda app, cfg, r, a: app.agent_action(a, r.body())),
    ("POST", "/api/ai/", lambda app, cfg, r, a: app.ai_action(a, r.body())),
    ("POST", "/api/branch/", lambda app, cfg, r, a: app.branch_action(a, r.body())),      # 0.41: Branch übernehmen
    ("POST", "/api/test/", lambda app, cfg, r, a: app.test_action(a, r.body())),          # 0.42: Testen von Hand
]


def _idea_patch(app, cfg, r, m):
    app.ideas.set_status(int(m.group(1)), r.body().get("status"))
    return {"ok": True}


def _idea_delete(app, cfg, r, m):
    app.ideas.delete(int(m.group(1)))
    return {"ok": True}


def _idea_run(app, cfg, r, m):
    fn = app.idea_assess if m.group(2) == "assess" else app.idea_tiny
    return fn(int(m.group(1)), r.body())


PATTERNS = [
    ("PATCH", re.compile(r"/api/ideas/(\d+)"), _idea_patch),
    ("DELETE", re.compile(r"/api/ideas/(\d+)"), _idea_delete),
    ("POST", re.compile(r"/api/ideas/(\d+)/(assess|tiny)"), _idea_run),
]


def find_route(method, path):
    """(funktion, argument) oder (None, None). Genaue Pfade zuerst, dann Präfixe, dann Muster."""
    fn = EXACT.get((method, path))
    if fn:
        return fn, None
    for m, prefix, fn in PREFIX:
        if m == method and path.startswith(prefix):
            return fn, ("create" if path == prefix and not prefix.endswith("/") else path.rsplit("/", 1)[1])
    for m, rx, fn in PATTERNS:
        hit = rx.fullmatch(path)
        if m == method and hit:
            return fn, hit
    return None, None


# ---------------------------------------------------------------- Zugriff (Slot 1): eine Entscheidung je Anfrage
# Wer fragt (dieser Rechner, gekoppeltes Gerät, Sitzung mit Zugangsschlüssel, niemand) und was gilt, an einer Stelle.
# Die Funktionen hier lesen nur; Antworten schreibt der Handler. Verträge: tests/test_access.py.

class Access:
    """Ergebnis von decide(). remote: nicht direkt von diesem Rechner; dev: gekoppeltes Gerät oder None; public: App-Hülle
    oder Koppeln (ohne Login). deny = (status, meldung, seite) beendet die Anfrage, redirect = Sitzungswert tauscht den
    Schlüssel gegen ein Cookie; log = (format, *args) für das Zugriffs-Log."""
    __slots__ = ("remote", "dev", "public", "deny", "redirect", "log")

    def __init__(self, remote=False, dev=None, public=False, deny=None, redirect=None, log=None):
        self.remote, self.dev, self.public, self.deny, self.redirect, self.log = remote, dev, public, deny, redirect, log

    @property
    def ok(self):
        return self.deny is None and self.redirect is None

    @property
    def other_device(self):
        """Gekoppelt oder von aussen (auch mit Zugangsschlüssel, 2026.49.3 AUD-01): keine Einstellungen, keine Aktionen am Rechner."""
        return self.dev is not None or self.remote


def allowed_hosts(cfg_hosts, phone_host, sock_ip):
    """Host-Namen, unter denen tinyops antwortet (gegen DNS-Rebinding). 0.46: die Adresse, über die die Anfrage kam
    (Handy im WLAN: http://192.168.…), ist kein DNS-Rebinding."""
    allowed = {"localhost", "127.0.0.1", "[::1]"} | {h.lower() for h in cfg_hosts} | ({phone_host} if phone_host else set())
    if sock_ip:
        sock_ip = sock_ip.lower()
        allowed |= {sock_ip, "[%s]" % sock_ip} if sock_ip not in ("0.0.0.0", "::") else set()
    return allowed


def machine_only(method, path):
    """Schreibende Aktionen, die nur am Rechner selbst gehen (nicht vom gekoppelten Gerät, nicht mit Zugangsschlüssel von aussen)."""
    return method != "GET" and (path.startswith("/api/settings") or path.startswith("/api/m365/") or path in ("/api/update/run", "/api/update/service", "/api/test/start", "/api/voice/kit", "/api/worktrees/clean", "/api/worktrees/closed", "/api/prompts/template") or path.startswith("/api/branch/") or path.startswith("/api/universes/") or path == "/api/feedback/send" or path in ("/api/review/level", "/api/testenv", "/api/testenv/plan"))


def decide(method, path, query, headers, client_ip, allowed, token, session, check_device):
    """Zugang für eine Anfrage: Host-Header (DNS-Rebinding), gekoppeltes Gerät, Zugriffsschlüssel, Custom-Header.
    check_device(cookie, authorization) wird höchstens einmal gerufen, und nur wenn die Anfrage nicht öffentlich ist."""
    host = (headers.get("Host") or "").lower()
    host = host.rsplit(":", 1)[0] if not host.endswith("]") else host
    if host not in allowed:
        return Access(deny=(403, "Host nicht erlaubt (allowed_hosts in der config.json).", False),
                      log=("Abgelehnt: Host %r von %s nicht in allowed_hosts", host, client_ip))
    remote = devices.is_remote(client_ip, headers.get("Host"), headers)
    if (method == "GET" and path in PUBLIC_GET) or (method == "POST" and path == "/api/pair/claim"):
        # 0.36: App-Hülle und Koppeln brauchen kein Login (verraten nichts)
        if method != "GET" and headers.get("X-Requested-With") != "tinyops":
            return Access(remote, public=True, deny=(403, "Header X-Requested-With fehlt.", False))
        return Access(remote, public=True)
    dev = check_device(headers.get("Cookie", ""), headers.get("Authorization", ""))
    if dev is None and remote and not token:
        # 0.36: von woanders (Handy, Proxy, anderer Host-Name) nur mit gekoppeltem Gerät
        return Access(remote, deny=(401, "Dieses Gerät ist nicht gekoppelt. Am Rechner: Einstellungen → App und Handy.",
                                    method == "GET" and path == "/"),
                      log=("Abgelehnt: %s %s von %s ohne gekoppeltes Gerät", method, path, client_ip))
    if token and dev is None and remote:    # 0.46: der Schlüssel gilt für Anfragen von aussen, dieser Rechner bleibt frei
        given = (urllib.parse.parse_qs(query).get("token") or [""])[0]
        if given and _eq(given, token):
            return Access(remote, redirect=session)     # Token einmal gegen ein Cookie tauschen und aus der Adresszeile entfernen
        cookie_val = ""
        for part in headers.get("Cookie", "").split(";"):
            k, _, v = part.strip().partition("=")
            if k == "tinyops":
                cookie_val = v
        if not cookie_val or not _eq(cookie_val, session):
            page = method == "GET" and path == "/" and ("wrong" if given else "login")      # 2026.53.2: Anmeldeseite statt roher Meldung
            return Access(remote, deny=(401, "Zugriffstoken fehlt: Seite einmal mit ?token=... öffnen.", page),
                          log=("Abgelehnt: kein gültiger Zugriffstoken von %s (%s)", client_ip, method))
    if method != "GET" and headers.get("X-Requested-With") != "tinyops":
        return Access(remote, dev, deny=(403, "Header X-Requested-With fehlt.", False),
                      log=("Abgelehnt: %s ohne X-Requested-With von %s", method, client_ip))
    return Access(remote, dev)


def make_handler(app, base, version, load_config):
    """Baut die Handler-Klasse für eine App. base, version und load_config kommen aus server.py (dort bleibt die Config)."""
    BASE, VERSION = base, version
    cfg = _Cfg(app)
    html = ui.page(BASE).encode("utf-8")   # 0.39: aus index.html, app.css und static/js zusammengesetzt
    token = app.access_token
    session = hashlib.sha256(("tinyops-session:" + token).encode("utf-8")).hexdigest() if token else ""

    class Handler(BaseHTTPRequestHandler):
        server_version = "tinyops"

        def log_message(self, fmt, *args):
            pass   # ersetzt durch log_request / Fehler-Logs unten

        def log_request(self, code="-", size="-"):
            # nur der Pfad, nie die Query: dort kann ?token=... stehen. Lesen im Takt (GET) nur im DEBUG-Log.
            path = scrub(urllib.parse.urlparse(self.path).path)
            ms = int((time.time() - getattr(self, "_t0", time.time())) * 1000)
            try:
                c = int(code)
            except (TypeError, ValueError):
                c = 0
            lvl = tlog.logging.WARNING if c >= 400 else (tlog.logging.DEBUG if self.command == "GET" else tlog.logging.INFO)
            hlog.log(lvl, "%s %s → %s (%d ms)", self.command, path, code, ms)

        # -- Antworten
        def _send(self, code, body, ctype="application/json", extra=None):
            if not isinstance(body, bytes):
                body = json.dumps(body, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", ctype + ("; charset=utf-8" if ctype.startswith(("text/", "application/")) else ""))
            self.send_header("Content-Length", str(len(body)))
            if "Cache-Control" not in (extra or {}):
                self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'")
            for k, v in dict(self._cors(), **(extra or {})).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def _cors(self):
            return devices.cors_headers(self.headers.get("Origin", ""), devices.app_origins((cfg.get("app") or {}).get("origins") or [])[0])

        def _err(self, code, msg):
            self._send(code, {"error": scrub(msg)})

        # -- Schutz: Host-Header (DNS-Rebinding), Zugriffstoken, Custom-Header; entschieden in decide() oben
        def _gate(self, parsed):
            try:
                sock_ip = self.connection.getsockname()[0]
            except (OSError, AttributeError, IndexError):
                sock_ip = ""
            phone_host = devices.phone_url((cfg.get("app") or {}).get("phone_url"))[1]
            acc = decide(self.command, parsed.path, parsed.query, self.headers, self.client_address[0],
                         allowed_hosts(cfg["allowed_hosts"], phone_host, sock_ip), token, session, app.devices.check)
            self._access = acc
            self._remote, self._dev, self._public = acc.remote, acc.dev, acc.public
            if acc.log:
                alog.warning(*acc.log)
            if sock_ip and sock_ip not in LOOPBACK:
                listen.seen(sock_ip, acc.deny is None)
            if acc.redirect is not None:
                self.send_response(302)
                self.send_header("Location", "/")
                self.send_header("Set-Cookie", "tinyops=%s; HttpOnly; SameSite=Strict; Path=/" % acc.redirect)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return None
            if acc.deny is not None:
                code, msg, page = acc.deny
                if page:
                    html_page = devices.NOT_PAIRED_PAGE if page is True else devices.login_page(page == "wrong")
                    self._send(code, html_page.encode("utf-8"), "text/html")
                else:
                    self._err(code, msg)
                return None
            return {}

        def _public_get(self, path):
            if path == "/manifest.webmanifest":
                return self._send(200, json.dumps(devices.MANIFEST, ensure_ascii=False).encode("utf-8"), "application/manifest+json")
            if path == "/sw.js":
                return self._send(200, (devices.SERVICE_WORKER % VERSION).encode("utf-8"), "text/javascript")
            if path == "/pair":
                return self._send(200, devices.PAIR_PAGE.encode("utf-8"), "text/html")
            f = BASE / "static" / path.lstrip("/")
            ctype = "image/svg+xml" if path.endswith(".svg") else "font/woff2" if path.endswith(".woff2") else "image/png"
            return self._send(200, f.read_bytes(), ctype, {"Cache-Control": "max-age=86400"})

        def _pair_route(self, method, path):
            """Koppeln (0.36). Codes erzeugen und Geräte verwalten nur am Rechner selbst, nie von einem gekoppelten Gerät aus."""
            if method == "POST" and path == "/api/pair/claim":
                b = self._body()
                try:
                    val, dev = app.devices.claim(b.get("code"), b.get("name"), self.headers.get("User-Agent", ""))
                except devices.DeviceError as e:
                    app.audit("device.pair", "", ok=False, error=str(e), ip=self.client_address[0])
                    return self._err(400, str(e))
                app.audit("device.pair", dev["name"], device=dev["id"], ip=self.client_address[0], mode="token" if b.get("mode") == "token" else "cookie")
                if b.get("mode") == "token":            # eigene App (E9/E11): Token im Körper, die App schickt es als «Authorization: Bearer …»
                    return self._send(200, {"ok": True, "device": dev["name"], "token": val, "version": VERSION})
                secure = (self.headers.get("X-Forwarded-Proto") or "").lower() == "https" or (cfg.get("app") or {}).get("phone_url", "").startswith("https://")
                return self._send(200, {"ok": True, "device": dev["name"]}, extra={"Set-Cookie": devices.cookie(val, secure)})
            if self._access.other_device:      # 2026.49.3 (AUD-01): auch nicht mit dem Zugangsschlüssel von aussen
                return self._err(403, "Geräte koppeln und entfernen geht nur am Rechner selbst.")
            if method == "GET" and path == "/api/pair/devices":
                return self._send(200, {"devices": app.devices.list(), "phone_url": (cfg.get("app") or {}).get("phone_url", "")})
            if method == "POST" and path == "/api/pair/start":
                try:
                    out = app.devices.new_code()
                except devices.DeviceError as e:
                    return self._err(400, str(e))
                app.audit("device.code", "", expires=out["expires"])
                phone = (cfg.get("app") or {}).get("phone_url", "")
                # 0.39: QR-Code mit Adresse und Code (nach #, geht nicht übers Netz und landet in keinem Log)
                link = phone.rstrip("/") + "/pair#code=" + out["code"] if phone else ""
                return self._send(200, dict(out, phone_url=phone, link=link, qr=qr.svg(link) if link else ""))
            if method == "POST" and path == "/api/pair/revoke":
                b = self._body()
                try:
                    app.devices.revoke(b.get("id"))
                except (devices.DeviceError, TypeError, ValueError) as e:
                    return self._err(400, str(e) or "Welches Gerät?")
                app.audit("device.revoke", str(b.get("id")))
                return self._send(200, {"devices": app.devices.list()})
            return self._err(404, "Nicht gefunden.")

        def _raw(self, limit):
            n = int(self.headers.get("Content-Length") or 0)
            if n > limit:
                raise UserError("Die Aufnahme ist zu lang.")
            return self.rfile.read(n) if n else b""

        def _body(self):
            n = int(self.headers.get("Content-Length") or 0)
            if n > 65536:
                raise UserError("Anfrage zu groß.")
            if not n:
                return {}
            try:
                return json.loads(self.rfile.read(n).decode("utf-8"))
            except ValueError:
                raise UserError("Ungültiges JSON.")

        def _route(self, method):
            self._t0 = time.time()
            parsed = urllib.parse.urlparse(self.path)
            if method == "GET" and parsed.path == "/healthz":   # für Kubernetes: ohne Token und Host-Prüfung, verrät nur die Version
                return self._send(200, {"ok": True, "version": VERSION})
            extra = self._gate(parsed)
            if extra is None:
                return
            path = parsed.path
            try:
                if self._public and method == "GET":        # 0.36: App-Hülle (Manifest, Service Worker, Icons) und Koppel-Seite
                    return self._public_get(path)
                if path.startswith("/api/pair/"):
                    return self._pair_route(method, path)
                if self._access.other_device and machine_only(method, path):
                    return self._err(403, "Einstellungen ändern und Aktionen am Rechner gehen nur am Rechner selbst, nicht von einem anderen Gerät (gekoppelt oder mit Zugangsschlüssel).")
                if method == "GET" and path == "/":
                    return self._send(200, html, "text/html", extra)
                if method == "GET" and path in ("/logo/jira", "/logo/gitlab"):
                    # Eigene Logo-Dateien des Nutzers: ~/.config/tinyops/logos/jira.svg|png (gitlab.svg|png). Fehlt eine, bleibt es beim Text.
                    name = path.rsplit("/", 1)[1]
                    for ext, ctype in (("svg", "image/svg+xml"), ("png", "image/png")):
                        f = store.home_dir() / "logos" / ("%s.%s" % (name, ext))
                        if f.is_file() and f.stat().st_size < 262144:
                            return self._send(200, f.read_bytes(), ctype, extra)
                    return self._err(404, "kein Logo hinterlegt")
                # -- 0.48: Live-Aktualisierung (Server-Sent Events): nur «etwas ist neu», Inhalte holt die Seite wie bisher
                if method == "GET" and path == "/api/events":
                    return self._events()
                # -- Einstellungen: Anzeigen, Verbindung testen, Speichern
                if path.startswith("/api/settings"):
                    return self._settings(method, path)
                # -- vorerst ausgeblendete Funktionen
                needs = ("ideas" if path.startswith("/api/ideas") else
                         "ai" if path.startswith("/api/ai/") else
                         "")
                if needs and not app.has(needs):
                    return self._err(404, "Diese Funktion ist ausgeschaltet (Einstellungen → Weitere Funktionen).")
                r = Req(self, method, path, parsed.query)
                fn, arg = find_route(method, path)
                if fn is None:
                    return self._err(404, "Nicht gefunden.")
                out = fn(app, cfg, r, arg) if arg is not None else fn(app, cfg, r)
                if isinstance(out, Resp):
                    return self._send(out.code, out.body, out.ctype, out.headers)
                return self._send(200, out)
            except UserError as e:
                hlog.warning("%s %s abgelehnt: %s", method, scrub(path), e)
                if e.data:
                    return self._send(400, dict(e.data, error=scrub(str(e))))
                return self._err(400, str(e))
            except (KeyError, TypeError, ValueError) as e:
                hlog.warning("%s %s: ungültige Anfrage (%s)", method, scrub(path), repr(e))
                return self._err(400, "Ungültige Anfrage.")
            except Exception as e:  # nie den Server abstürzen lassen
                hlog.exception("Unbehandelter Fehler bei %s %s", method, scrub(path))
                return self._err(500, "Interner Fehler, siehe Konsole.")

        def _events(self, minutes=10, tick=5.0):
            """Hält die Verbindung höchstens `minutes` offen (der Browser verbindet sich dann neu), meldet jede Änderung als
            «change». Läuft ein Agent, fragt der Server alle `tick` Sekunden dessen Stand ab (wie bisher die Seite alle 5 s)."""
            hub = getattr(app, "hub", None)
            if hub is None or not hub.join():
                return self._err(503, "Zu viele offene Live-Verbindungen.")
            try:
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("X-Accel-Buffering", "no")
                self.end_headers()
                self.close_connection = True
                seen = hub.version
                self.wfile.write(("retry: 3000\nevent: hello\ndata: {\"v\": %d}\n\n" % seen).encode())
                self.wfile.flush()
                end, quiet = time.time() + minutes * 60, 0.0
                while time.time() < end:
                    v, topics = hub.wait(seen, tick)
                    if v != seen:
                        seen, quiet = v, 0.0
                        self.wfile.write(("event: change\ndata: %s\n\n" % json.dumps({"v": v, "topics": topics})).encode())
                    else:
                        quiet += tick
                        try:
                            if app.agents and app.store.agent_runs(status="läuft", limit=1):
                                app.agents.poll()          # Änderungen melden sich über links.ON_RUNS selbst
                        except Exception as e:             # noqa: BLE001  der Strom darf daran nicht sterben
                            hlog.debug("Live: Agenten abfragen: %s", scrub(e))
                        if quiet >= 20:
                            quiet = 0.0
                            self.wfile.write(b": ping\n\n")
                    self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
                pass
            finally:
                hub.leave()

        def _settings(self, method, path):
            stored = _stored(app)
            if method == "GET" and path == "/api/settings":
                return self._send(200, dict(settings.view(app.cfg if not app.demo else load_config(None), app.config_path),
                                            demo=app.demo, problems=list(app.problems), configured=app.configured, hints=app.settings_hints(),
                                            listen={"bind": getattr(app, "listen_bind", "127.0.0.1"), "key": bool(token),
                                                    "lan": devices.lan_addresses(), "ifaces": devices.lan_interfaces(), "status": dict(listen.STATUS), "seen": dict(listen.SEEN),
                                                    "env": bool((os.environ.get("TINYOPS_BIND") or "").strip()), "wsl": devices.in_wsl()}))
            if method != "POST":
                return self._err(404, "Nicht gefunden.")
            body = self._body()
            kind = path[len("/api/settings/test/"):] if path.startswith("/api/settings/test/") else ""
            if kind in SETTINGS_TESTS:
                label, fn = SETTINGS_TESTS[kind]
                res = fn(body, stored)
                hlog.info("Test %s: %s", label, "ok" if res["ok"] else "; ".join("%s: %s" % (x["title"], x["detail"]) for x in res["steps"] if x["status"] == "fail"))
                if kind == "llm":
                    for x in res["steps"]:
                        if x["status"] == "warn":
                            hlog.warning("Test KI, Warnung bei «%s»: %s", x["title"], x["detail"])
                return self._send(200, res)
            if path == "/api/settings/feedback":        # 2026.49.6: hier, nicht in der Tabelle (alles unter /api/settings landet in diesem Zweig)
                return self._send(200, app.feedback_settings(body))
            if path == "/api/settings/github/repos":
                return self._send(200, settings.search_github(body, stored))
            if path == "/api/settings/projects":
                return self._send(200, settings.search_projects(body, stored))
            if path == "/api/settings/identity":
                return self._send(200, settings.suggest_identity(body, stored))
            if path == "/api/settings/access_key":      # 0.46: Zugangsschlüssel für den Zugriff aus dem Netz erzeugen
                if app.demo:
                    return self._err(400, "Im Demo-Modus aus.")
                hosts = listen.only(app.cfg.get("bind")) or devices.lan_addresses()
                if body.get("only"):                    # im Formular eingetragen, noch nicht gespeichert: Link und QR-Code nennen schon diese Adresse
                    want, bad = listen.with_home([x.strip() for x in str(body["only"]).split(",") if x.strip()])
                    if bad:
                        return self._err(400, bad)
                    hosts = listen.only(want) or hosts
                key = pysecrets.token_urlsafe(24)
                where = store.set_secret("access_token", key)
                app.audit("settings.access_key", "", stored=where)
                urls = ["http://%s:%d/?token=%s" % (h, app.cfg["port"], key) for h in hosts]
                return self._send(200, {"key": key, "where": where, "urls": urls, "qr": qr.svg(urls[0]) if urls else "",
                                        "active": bool(token) and _eq(key, token)})
            if path == "/api/settings/restart":         # 0.46: neu starten, damit Adresse und Schlüssel gelten
                if app.demo:
                    return self._err(400, "Im Demo-Modus aus.")
                app.audit("settings.restart", "", bind=app.cfg.get("bind"))
                app.updater.restart()
                return self._send(200, {"restarting": True})
            if path == "/api/settings/save":
                if app.demo:
                    return self._err(400, "Im Demo-Modus werden keine Einstellungen gespeichert.")
                disk = {}
                if app.config_path.exists():
                    with open(app.config_path, encoding="utf-8") as f:
                        disk = json.load(f)
                new, errors = settings.build_config(disk, body)
                if errors:
                    return self._send(400, {"error": "Einige Angaben sind ungültig.", "errors": errors})
                where, serr = settings.save_secrets(body)
                if serr:
                    return self._send(400, {"error": "Secret konnte nicht gespeichert werden.", "errors": serr})
                settings.write_config(app.config_path, new)
                changed = sorted(k for k in set(disk) | set(new) if disk.get(k) != new.get(k))
                if changed or where:                           # 0.35: Speichern ohne Änderung steht nicht im Verlauf
                    app.audit("settings.save", "", sections=changed, stored=sorted(where))
                log.info("Einstellungen gespeichert: GitLab %s, Jira %s, %d Projekt(e), Secrets neu: %s",
                         new.get("gitlab_url") or "-", (new.get("jira") or {}).get("url") or "-", len(new["projects"]),
                         ", ".join(where) or "keine")
                app.reload()
                return self._send(200, {"saved": True, "secrets": where, "problems": list(app.problems), "configured": app.configured})
            return self._err(404, "Nicht gefunden.")

        def do_GET(self):
            self._route("GET")

        def do_POST(self):
            self._route("POST")

        def do_PATCH(self):
            self._route("PATCH")

        def do_DELETE(self):
            self._route("DELETE")

        def do_OPTIONS(self):
            """CORS-Vorabfrage der eigenen App (0.36.2). Nur für eingetragene Adressen und nur für /api/."""
            h = self._cors()
            path = urllib.parse.urlparse(self.path).path
            self.send_response(204 if h and path.startswith("/api/") else 403)
            for k, v in (h if path.startswith("/api/") else {}).items():
                self.send_header(k, v)
            self.send_header("Content-Length", "0")
            self.end_headers()

    return Handler
