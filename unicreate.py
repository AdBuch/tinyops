"""Universum anlegen aus dem Lauf: `tinyops-env anlegen` (2026.53.3, Endspurt A, siebter Teil, E27). Fachbereich Universen.

Ein Agent auf dem Rechner von tinyops bittet, das Universum seiner Aufgabe anzulegen, wie «Anlegen» unter Universen: mit einer
eingerichteten Vorlage (Variante), sein eigener Lauf als Quelle für sein Repo (der letzte Commit auf dem Branch des Laufs, der noch
läuft; nach dem Lauf zieht das Universum wie bisher nach), die anderen Repos wie im Dialog vorgewählt. Die Bitte
geht über dieselben Dateien wie `tinyops-env starten` ($R/<nr>.envreq, Antwort $R/<nr>.envres.<K>, Nummern gemeinsam; unienv).

Regeln: nur Agenten auf dem Rechner von tinyops; nur, solange die Aufgabe noch kein Universum hat; höchstens ein Anlegen je Lauf;
nur mit einer Vorlage, die du eingerichtet hast (gibt es mehrere, nennt der Agent sie mit -v); IntelliJ öffnet nicht. Umsysteme
startet es nicht (das ist `tinyops-env starten`). Stoppen, Entfernen und Bearbeiten bleiben bei dir.

Ergebnis gegen den Zustand geprüft: «ok» erst, wenn das Universum mit dem Ticket der Aufgabe im Store steht. Schlägt das Anlegen fehl,
nimmt unibuild zurück, was es angelegt hat. Ein sicherer Fehlschlag («fehler», zählt nicht als Anlegen) ist es nur, wenn noch nichts
nach aussen geschrieben war (Vorwahl, Auswahl; unibuild.Progress.wrote_nothing). Scheitert es später, oder ist der Auftrag weg
(tinyops neu gestartet) und kein Universum da, heisst die Antwort «unklar»: dann sieht der Mensch unter Universen und Worktrees nach,
statt dass der Agent blind ein zweites Mal anlegt.

Hier stehen Regeln und der Ablauf eines Auftrags; Dialog-Vorwahl, Anlegen, Thread und Audit sind übergebene Adapter (Ports, area_universe).
"""
import re
import time
from dataclasses import dataclass
from typing import Callable

ACTION = "anlegen"
MAX_CREATES = 1                        # je Lauf; ein zweites Universum zur selben Aufgabe legst du an
WAIT_MAX = 900                         # Sekunden; so lange darf das Anlegen dauern (Worktrees, docker compose config)
VARIANT_ERE = "^[a-z0-9][a-z0-9-]{0,29}$"   # wie universe.slug(…, 30) für die Kennung einer Vorlage
JOB = "legt an"                        # Zustand im Auftrag (area_universe._uni_jobs) während des Anlegens
_VARIANT = re.compile(VARIANT_ERE)
_CTRL = re.compile(r"[\x00-\x1f\x7f]")


def variant_ok(v):
    return isinstance(v, str) and bool(_VARIANT.match(v)) and "\n" not in v


def _one(v, n=300):
    s = " ".join(_CTRL.sub(" ", str(v if v is not None else "")).split())[:n]
    return s[1:].lstrip() if s.startswith("@") else s


def _reply(k, st, msg):
    return (k, "%s\n%s\n" % (st, _one(msg, 600)))


def _slug(s, n=30):
    return re.sub(r"-+", "-", re.sub(r"[^a-z0-9]+", "-", str(s or "").lower())).strip("-")[:n].strip("-")


def name_for(ticket, have):
    """Name des neuen Universums aus dem Ticket (wie universe.slug), frei unter den vorhandenen; "" wenn keiner frei ist."""
    base = _slug(ticket, 26)
    if len(base) < 2:
        base = ("u-" + base).strip("-") if base else ""
    if len(base) < 2:
        return ""
    taken = set(have or [])
    for n in [base] + ["%s-%d" % (base, i) for i in range(2, 6)]:
        if n not in taken:
            return n
    return ""


def pick_variant(variants, wanted):
    """Welche Vorlage: mit -v genau diese, sonst die einzige. (Vorlage, Grund)."""
    vs = [v for v in variants or [] if isinstance(v, dict) and v.get("id") and v.get("template")]
    if not vs:
        return None, "Unter Universen ist noch keine Vorlage eingerichtet; das macht der Mensch. Frag mit tinyops-ask."
    if wanted:
        v = next((x for x in vs if x["id"] == wanted), None)
        return (v, "") if v else (None, "Die Vorlage %s gibt es nicht. Vorlagen: %s" % (wanted, _list(vs)))
    if len(vs) == 1:
        return vs[0], ""
    return None, "Es gibt mehrere Vorlagen; nenne eine mit -v: %s" % _list(vs)


def _list(vs):
    return ", ".join("%s (%s)" % (v["id"], _one(v.get("name"), 60)) for v in vs[:10])


def busy(jobs, ticket):
    """Wird zu diesem Ticket gerade ein Universum angelegt (auch aus einem anderen Lauf)? Name oder ""."""
    return next((n for n, j in (jobs or {}).items() if isinstance(j, dict) and j.get("state") == JOB and j.get("key") == str(ticket or "")), "")


def accept(req, e, mine, variants, have, max_open, local, now, jobs=None):
    """Neue Bitte «anlegen» annehmen oder ablehnen. e: Stand des Laufs (done, starts, creates), schon kopiert.
    mine: Universen der Aufgabe (unienv.of_task), have: Namen aller Universen, jobs: Aufträge (was gerade angelegt wird, zählt mit).
    → (Stand, Antwort oder None, Plan oder None)."""
    k = req["id"]
    creates = int(e.get("creates") or 0)
    making = [n for n, j in (jobs or {}).items() if isinstance(j, dict) and j.get("state") == JOB]
    have = list(have or []) + [n for n in making if n not in (have or [])]
    rep = None
    other = busy(jobs, req.get("ticket"))
    if not local:
        rep = _reply(k, "abgelehnt", "Anlegen geht nur für Agenten auf dem Rechner von tinyops; frag mit tinyops-ask.")
    elif mine:
        rep = _reply(k, "abgelehnt", "Zu dieser Aufgabe gibt es schon das Universum %s. tinyops-env zeigt es, tinyops-env starten startet "
                                     "die Umsysteme; ein weiteres legt der Mensch an." % mine[0].get("name"))
    elif other:
        rep = _reply(k, "abgelehnt", "Das Universum %s zu dieser Aufgabe wird gerade angelegt. Warte einen Moment, dann tinyops-env." % other)
    elif creates >= MAX_CREATES:
        rep = _reply(k, "abgelehnt", "In diesem Lauf wurde schon ein Universum angelegt. Weitere entscheidet der Mensch; frag mit tinyops-ask.")
    elif len(have or []) >= max_open:
        rep = _reply(k, "abgelehnt", "Schon %d Universen auf diesem Rechner. Eines entfernen entscheidet der Mensch; frag mit tinyops-ask." % max_open)
    if rep:
        e["done"] = k
        return e, rep, None
    v, why = pick_variant(variants, req.get("variant") or "")
    name = name_for(req.get("ticket") or "", have) if v else ""
    if not v or not name:
        e["done"] = k
        return e, _reply(k, "abgelehnt", why or "Für dieses Ticket findet tinyops keinen freien Namen; frag mit tinyops-ask."), None
    e["creates"] = creates + 1
    e["pending"] = {"id": k, "action": ACTION, "name": name, "since": now}
    return e, None, {"name": name, "variant": v["id"]}


def resolve(p, e, mine, jobs, now):
    """Offene Bitte «anlegen» gegen den Zustand prüfen. p: pending, jobs: {Name: {state, why}}. → (Stand, Antwort oder None)."""
    name = p.get("name")
    job = (jobs or {}).get(name) or {}
    since = p.get("since") if isinstance(p.get("since"), (int, float)) and not isinstance(p.get("since"), bool) else now
    rep = None
    if any(u.get("name") == name for u in mine or []):
        rep = _reply(p["id"], "ok", "Universum %s angelegt. tinyops-env zeigt es jetzt; die Umsysteme startest du mit tinyops-env starten." % name)
    elif job.get("state") == JOB and now - since <= WAIT_MAX:
        e["pending"] = p
    elif job.get("state") == JOB:
        rep = _reply(p["id"], "unklar", "Universum %s: nach %d Minuten nicht fertig angelegt. Nicht nochmals anlegen; der Mensch sieht unter "
                                        "Universen nach (frag mit tinyops-ask)." % (name, WAIT_MAX // 60))
    elif job.get("state") == "fehler" and job.get("clean") is True:
        rep = _reply(p["id"], "fehler", "Universum %s nicht angelegt, es ist nichts geblieben: %s" % (name, _one(job.get("why"), 400)))
        e["creates"] = max(0, int(e.get("creates") or 0) - 1)     # Review vom 28.12.: nichts angelegt, zählt nicht
        if not e["creates"]:
            e.pop("creates")
    elif job.get("state") == "fehler":
        rep = _reply(p["id"], "unklar", "Universum %s nicht angelegt, aber nicht alles liess sich zurücknehmen: %s. Nicht nochmals anlegen; "
                                        "der Mensch räumt unter Universen und Worktrees auf (frag mit tinyops-ask)." % (name, _one(job.get("why"), 300)))
    else:
        rep = _reply(p["id"], "unklar", "Universum %s: tinyops weiss nicht, ob es angelegt wurde (z. B. neu gestartet). Nicht nochmals anlegen; "
                                        "der Mensch sieht unter Universen nach (frag mit tinyops-ask)." % name)
    if rep:
        e["done"] = max(int(e.get("done") or 0), p["id"])
    return e, rep


def body(prep, plan, ticket, run_id):
    """Anfrage für universe_create aus der Vorwahl des Dialogs (universe_prepare), wie «Testen mit einem Klick» (2026.51.4):
    je Repo die Vorwahl, der Lauf als Quelle, Run-Configs, Profile und Compose aus der Vorlage, IntelliJ geschlossen. Rein."""
    if not prep or prep.get("error"):
        raise ValueError((prep or {}).get("error") or "Vorwahl fehlt.")
    tpl = prep.get("template") or {}
    if not tpl.get("path"):
        raise ValueError("Die Vorlage hat keinen Aggregator, der sich lesen lässt.")
    repos = {r["name"]: r["pick"] for r in prep.get("repos") or [] if isinstance(r, dict) and r.get("name") and isinstance(r.get("pick"), dict)}
    return {"name": plan["name"], "key": str(ticket or "")[:40], "template": tpl["path"], "variant": plan["variant"], "repos": repos,
            "source": {"kind": "run", "run": int(run_id)}, "open": False}


@dataclass
class Ports:
    """Adapter für einen Auftrag «anlegen»."""
    prepare: Callable              # (Ticket, Vorlage, Quelle) → Vorwahl wie universe_prepare
    create: Callable               # Anfrage → Datensatz (universe_create; nimmt bei Fehler zurück)
    jobs: dict                     # Aufträge der Universen (Name → {state, why})
    audit: Callable                # (aktion, ziel, **details)
    scrub: Callable = str          # Fehlertext ohne Geheimnisse
    notify: Callable = lambda: None  # Oberfläche neu laden lassen


def mark(jobs, plan, ticket, now=None):
    """Den Auftrag eintragen, bevor der Thread startet: so sieht der nächste Schritt (resolve, accept) ihn sicher."""
    st = {"state": JOB, "why": "", "key": str(ticket or ""), "ts": time.time() if now is None else now}
    jobs[plan["name"]] = st
    return st


def work(plan, ticket, run_id, reason, ports):
    """Der Auftrag selbst (im Thread des Aufrufers, nach mark). Setzt den Zustand in ports.jobs; das Ergebnis liest resolve."""
    name = plan["name"]
    st = ports.jobs.get(name) or mark(ports.jobs, plan, ticket)
    ok = False
    try:
        src = {"kind": "run", "run": int(run_id)}
        b = body(ports.prepare(ticket, plan["variant"], src), plan, ticket, run_id)
    except Exception as e:                     # noqa: BLE001  vor dem Anlegen: es ist sicher nichts entstanden
        st.update(state="fehler", why=ports.scrub(str(e))[:400], clean=True)
        b = None
    if b is not None:
        try:
            ports.create(b)
            ok = True
            ports.jobs.pop(name, None)
        except Exception as e:                 # noqa: BLE001  jeder Fehler wird die Antwort an den Agenten
            # Review vom 28.12.: sicher nur, wenn das Anlegen bestätigt, dass nichts geschrieben war (undo_ok, area_universe._uni_build)
            st.update(state="fehler", why=ports.scrub(str(e))[:400], clean=getattr(e, "undo_ok", False) is True)
    ports.audit("universe.create_request", ticket or name, ok=ok, actor="agent", name=name, run=int(run_id), variant=plan["variant"],
                reason=_one(reason, 300))
    try:
        ports.notify()
    except Exception:                          # noqa: BLE001  nur eine Auffrischung der Oberfläche
        pass
    return ok
