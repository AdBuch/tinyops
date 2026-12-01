"""Timeline «Heute» für das Dashboard (0.48): wer macht wann was, und was steht an.

Eine Zeile je Agent, der heute gearbeitet hat oder gerade arbeitet, und eine für dich (deine Zeit auf Aufgaben, und wo ein fertiger
Lauf auf dich wartet). Was läuft, bekommt ein geschätztes Ende aus den letzten Läufen desselben Agenten in derselben Phase.
Reine Funktionen ohne Datenbank: `build(runs, segs, names, now)`; die App reicht Läufe, Zeitabschnitte und Agenten-Namen hinein.
"""
import time
from datetime import datetime

PHASE_L = {"plan": "Planen", "develop": "Entwickeln", "review": "Review", "test": "Test"}
FAILED = ("fehlgeschlagen", "abgelaufen", "verloren", "abgebrochen")


def _day_start(now):
    d = datetime.fromtimestamp(now)
    return datetime(d.year, d.month, d.day).timestamp()


def _median(xs):
    xs = sorted(xs)
    if not xs:
        return None
    n = len(xs)
    return xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2.0


def waits_on_you(r):
    """Fertig, aber noch ohne deine Entscheidung und ohne nächsten Lauf. Planen und Entwickeln brauchen immer eine Freigabe;
    bei Review und Test reicht es, dass du ihn angesehen hast (wie flow.py)."""
    if r.get("status") != "fertig" or r.get("gate") or str(r.get("next_run") or "").strip():
        return False
    return (r.get("phase") or "develop") in ("plan", "develop") or not r.get("ack")


def eta(r, history, now):
    """Geschätztes Ende eines laufenden Laufs: Median der letzten 8 fertigen Läufe desselben Agenten in derselben Phase
    (sonst derselben Phase), ab 2 Läufen. None, wenn es keine Schätzung gibt oder er schon länger braucht als üblich."""
    ph = r.get("phase") or "develop"
    done = [x for x in history if x.get("status") == "fertig" and x.get("started") and x.get("finished") and x["id"] != r["id"]
            and (x.get("phase") or "develop") == ph]
    same = [x for x in done if x.get("agent") == r.get("agent")][:8]
    pool = same if len(same) >= 2 else done[:8]
    if len(pool) < 2 or not r.get("started"):
        return None, 0
    m = _median([x["finished"] - x["started"] for x in pool])
    end = r["started"] + m
    return (end if end > now + 60 else None), len(pool)


def _wait_stats(runs, by_id, a, b, now):
    """Wie lange fertige Läufe im Zeitraum [a, b) auf dich gewartet haben: bis zum nächsten Lauf; wartet er noch, bis jetzt."""
    out = []
    for r in runs:
        f = r.get("finished")
        if not f or not (a <= f < b) or r.get("status") != "fertig":
            continue
        nxt = by_id.get(int(r["next_run"])) if str(r.get("next_run") or "").isdigit() else None
        if nxt and nxt.get("created"):
            out.append(max(0.0, nxt["created"] - f))
        elif waits_on_you(r):
            out.append(max(0.0, min(now, b) - f))
    return out


def build(runs, segs, names, now=None, order=None):
    """runs: Läufe (neueste zuerst, wie die Datenbank sie liefert), segs: deine Zeitabschnitte von heute (timesheet.segments),
    names: Agent-ID → Name, order: Agent-IDs in der Reihenfolge der Einstellungen."""
    now = now or time.time()
    day = _day_start(now)
    by_id = {r["id"]: r for r in runs}
    lanes, nxt = {}, []
    lo, hi = day + 8 * 3600, day + 18 * 3600

    def lane(aid):
        if aid not in lanes:
            lanes[aid] = {"id": aid, "name": names.get(aid, aid), "blocks": []}
        return lanes[aid]

    def label(r):
        return "%s %s" % (r.get("ticket") or "", PHASE_L.get(r.get("phase") or "develop", ""))

    me = {"id": "", "name": "Du", "blocks": [], "me": True}
    for r in runs:
        st, fin = r.get("started"), r.get("finished")
        active = r.get("status") == "läuft"
        if waits_on_you(r) and fin and fin >= day - 7 * 86400:
            k = r.get("ticket") or ""
            me["blocks"].append({"key": k, "run": r["id"], "phase": r.get("phase") or "develop", "start": max(fin, day), "end": now, "kind": "wait",
                                 "label": "wartet: " + k})
            nxt.append({"at": None, "who": "Du", "text": "%s von %s für %s ansehen" % (PHASE_L.get(r.get("phase") or "develop", ""), names.get(r["agent"], r["agent"]), k),
                        "key": k, "run": r["id"], "now": True, "since": fin})
        if r.get("status") == "zugewiesen":
            if (r.get("created") or 0) < day - 2 * 86400:
                continue
            nxt.append({"at": None, "who": "Du", "text": "%s starten: %s ist zugewiesen" % (label(r).strip(), names.get(r["agent"], r["agent"])),
                        "key": r.get("ticket") or "", "run": r["id"]})
            continue
        if not st or (not active and (fin or 0) < day):
            continue
        L, base = lane(r["agent"]), {"key": r.get("ticket") or "", "run": r["id"], "phase": r.get("phase") or "develop"}
        if active:
            L["blocks"].append(dict(base, start=max(st, day), end=now, kind="run", label=label(r)))
            e, n = eta(r, runs, now)
            if e:
                L["blocks"].append(dict(base, start=now, end=e, kind="plan", label="bis ca. " + datetime.fromtimestamp(e).strftime("%H:%M")))
                nxt.append({"at": e, "who": names.get(r["agent"], r["agent"]), "text": "ist mit %s fertig (geschätzt aus %d Läufen)" % (label(r).strip(), n),
                            "key": base["key"], "run": r["id"]})
                hi = max(hi, e + 1800)
            else:
                nxt.append({"at": None, "who": names.get(r["agent"], r["agent"]), "text": "arbeitet an %s seit %d min%s" % (
                    label(r).strip(), round((now - st) / 60), ", länger als sonst" if n else ""), "key": base["key"], "run": r["id"]})
            if r.get("question"):
                nxt.append({"at": None, "who": "Du", "text": "%s fragt zu %s" % (names.get(r["agent"], r["agent"]), base["key"]), "key": base["key"],
                            "run": r["id"], "now": True})
        else:
            L["blocks"].append(dict(base, start=max(st, day), end=max(fin or st, st + 60), kind="fail" if r.get("status") in FAILED else "done",
                                    label=label(r)))
        lo = min(lo, max(st, day))
    for s in segs or []:
        b = me["blocks"]
        k = s.get("key") or ""
        if b and b[-1].get("kind") in ("done", "run") and b[-1]["key"] == k and s["s"] - b[-1]["end"] < 120:
            b[-1]["end"] = s["e"]
            b[-1]["kind"] = "run" if s.get("open") else "done"
        else:
            b.append({"key": k, "title": s.get("title") or "", "start": s["s"], "end": s["e"], "kind": "run" if s.get("open") else "done",
                      "label": k, "run": None})
        lo = min(lo, s["s"])
    me["blocks"].sort(key=lambda x: x["start"])
    ids = [a for a in (order or []) if a in lanes] + sorted(a for a in lanes if a not in (order or []))
    hi = max(hi, now + 1800)
    lo = max(day, min(lo, now - 3600))
    w = _wait_stats(runs, by_id, day, day + 86400, now)
    wy = _wait_stats(runs, by_id, day - 86400, day, now)
    nxt.sort(key=lambda x: (0 if x.get("now") else 1, x.get("since") or 0, x["at"] or now))
    return {"start": lo, "end": hi, "now": now, "lanes": [lanes[a] for a in ids] + [me],
            "next": nxt[:6], "wait": {"today": _median(w), "yesterday": _median(wy), "n": len(w),
                                      "now": sum(1 for r in runs if waits_on_you(r) and (r.get("finished") or 0) >= day - 7 * 86400)},
            "focus_secs": int(sum(s["e"] - s["s"] for s in segs or []))}
