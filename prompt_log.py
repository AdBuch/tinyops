"""Prompt-Verlauf, erster Teil (0.48): je Lauf festhalten, aus welcher Vorlage (und welcher Fassung davon) der Auftrag kam und was
tinyops vorgeschlagen hat. Ausgewertet wird das in 0.51 («was war ein Prompt, und was musste geändert werden»).

- `remember` merkt sich beim Vorschlag (prompt_info) je Agent und Ticket Vorlage, Fassung und Text, im Speicher, höchstens zwei Stunden.
- `apply` schreibt das beim Start an den Lauf. Gleicher Text wie gesendet: nur «=», damit die Datenbank nicht doppelt wächst.
Alles bleibt in der Datenbank von tinyops (Prompts enthalten Tickettext), nichts geht nach aussen.
"""
import hashlib
import threading
import time

KEEP = 7200
MAX = 60000
_lock = threading.Lock()


def version(path, custom=False):
    """Kurzer Fingerabdruck der Vorlage, wie sie gerade gilt. «c:» davor, wenn es deine Fassung ist (0.47)."""
    try:
        text = path.read_bytes()
    except OSError:
        return ""
    return ("c:" if custom else "") + hashlib.sha1(text).hexdigest()[:10]


def remember(svc, aid, ticket, template, prompt):
    if not hasattr(svc, "_proposed"):
        svc._proposed = {}
    try:
        p = svc.tpl_path(template)
        ver = version(p, p.parent == svc.tpl_dir())
    except Exception:      # noqa: BLE001  ohne Fassung geht es auch
        ver = ""
    with _lock:
        now = time.time()
        for k in [k for k, v in svc._proposed.items() if now - v["ts"] > KEEP]:
            del svc._proposed[k]
        svc._proposed[(str(aid), str(ticket or ""))] = {"tpl": template or "", "ver": ver, "prompt": (prompt or "")[:MAX], "ts": now}


def apply(svc, run, prompt):
    """Beim Start: Vorschlag zu diesem Agenten und Ticket an den Lauf schreiben (falls es einen gab)."""
    with _lock:
        p = (getattr(svc, "_proposed", None) or {}).pop((str(run["agent"]), str(run["ticket"] or "")), None)
    if not p or time.time() - p["ts"] > KEEP:
        return
    same = (prompt or "").strip() == p["prompt"].strip()
    svc.store.agent_run_update(run["id"], tpl=p["tpl"], tpl_ver=p["ver"], prompt_default="=" if same else p["prompt"])
