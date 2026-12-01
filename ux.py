"""UI-Nutzung (0.22): Klicks, Mausbewegung, Tasten und Ansichten lokal erfassen, auswerten und als Bericht ausgeben.

Zweck: die Oberfläche verbessern. Der Bericht ist zum Kopieren gedacht (z. B. zurück an Claude), sonst verlässt nichts den Rechner.

Was erfasst wird, und was nicht:
* Klicks mit einer Beschreibung des Elements (Art, id, data-Attribut, kurze Beschriftung von Knöpfen; Ziffern als #),
  Position relativ zum Fenster, Zögern (Zeit vom Hovern bis zum Klick), Ansicht und umgebender Dialog/Bereich.
* Klicks ins Leere («tote Klicks»), Tasten ausserhalb von Eingabefeldern, Ansichtswechsel, Dialoge auf/zu,
  Mausweg und eine grobe Verteilung je Ansicht (12 × 8 Felder), Fenstergrösse, JavaScript-Fehler.
* Nie: Text aus Eingabefeldern, Inhalte von Zeilen und Karten (Ticket-Titel), Tastendrücke in Feldern (nur «getippt in»).
  Ausnahme: ein «Wunsch an tinyops», den du ausdrücklich dafür schreibst (0.30). Er steht als Text im Bericht, damit er zurückfindet.

Seit 0.47 zusätzlich: lange angesehen ohne Klick, wie tief in einem Bereich gescrollt wird, wo Text markiert wird (nur wo und
wie lang, nie der Text), Kopieren (Knopf mit seiner Bezeichnung oder Ctrl+C), Zeit bis zur ersten Aktion in Dialogen und im
Detail-Panel. Dazu im Bericht aus tinyops selbst: Agenten-Läufe (Dauer, wie lange sie auf dich warten) und welche Funktionen
du laut Verlauf benutzt hast.

Seit 0.30 zusätzlich: Version je Sitzung (Auffälliges zählt nur für die neueste), Fehlermeldungen, die das Panel gezeigt hat
(als Vorlage: Ticket-Keys und Zahlen ersetzt), langsame Antworten je Endpunkt, aufgeklappte Hilfen, nie geöffnete Ansichten.
"""
import json
import re
import sqlite3
import threading
import time
from collections import Counter, defaultdict
from pathlib import Path

import briefing
import dbschema
import secretstore as store

KINDS = {"click", "dead", "key", "type", "view", "dialog", "move", "env", "error", "wish", "fail", "slow", "help",
         "linger", "scroll", "select", "copy"}      # 0.47
SLOW_MS = 1500
KEY_T = re.compile(r"\b[A-Z][A-Z0-9_]{1,15}-\d+\b")


def template(msg, n=140):
    """Fehlermeldung ohne Einzelheiten: Ticket-Keys → KEY, Zahlen → #, Zitate gekürzt."""
    m = KEY_T.sub("KEY", str(msg or ""))
    m = re.sub(r"«[^»]{0,200}»", "«…»", m)
    m = re.sub(r"\d+", "#", m)
    return _txt(m, n)
GRID_W, GRID_H = 12, 8
MAX_BATCH = 600
SHADES = " .:-=+*#%@"


def _txt(v, n=120):
    s = store.scrub_all(" ".join(str(v or "").split()))
    return s[:n]


class UxLog:
    def __init__(self, path):
        self.path = Path(path)
        self.lock = threading.Lock()
        self._pruned = 0.0

    def _conn(self):
        dbschema.ensure(self.path)
        c = sqlite3.connect(str(self.path), timeout=10)
        c.row_factory = sqlite3.Row
        return c

    def add_batch(self, sess, events, days=30, now=None):
        now = now or time.time()
        sess = re.sub(r"[^a-z0-9]", "", str(sess or "").lower())[:16] or "x"
        rows = []
        for e in (events or [])[:MAX_BATCH]:
            if not isinstance(e, dict) or e.get("k") not in KINDS:
                continue
            try:
                ts = float(e.get("ts") or now)
            except (TypeError, ValueError):
                ts = now
            if abs(ts - now) > 3 * 86400:          # Uhr verstellt oder Unsinn
                ts = now
            x, y = e.get("x"), e.get("y")
            x = min(1.0, max(0.0, float(x))) if isinstance(x, (int, float)) else None
            y = min(1.0, max(0.0, float(y))) if isinstance(y, (int, float)) else None
            extra = e.get("e")
            if e["k"] == "fail" and isinstance(extra, dict):
                extra = dict(extra, m=template(extra.get("m")))
            extra = json.dumps(extra, ensure_ascii=False) if isinstance(extra, (dict, list)) else _txt(extra, 200) if extra else ""
            if len(extra) > 4000:
                extra = ""                               # lieber ohne Zusatz als abgeschnittenes JSON
            rows.append((ts, sess, _txt(e.get("v"), 20), e["k"], _txt(e.get("t")), _txt(e.get("c"), 40), x, y, extra))
        if not rows:
            return 0
        with self.lock:
            c = self._conn()
            try:
                c.executemany("insert into ux_event(ts, sess, view, kind, target, ctx, x, y, extra) values(?,?,?,?,?,?,?,?,?)", rows)
                if days and now - self._pruned > 3600:
                    c.execute("delete from ux_event where ts < ?", (now - days * 86400,))
                    self._pruned = now
                c.commit()
            finally:
                c.close()
        return len(rows)

    def add_wish(self, sess, text, view="", trail=(), version="", now=None):
        """Wunsch an tinyops: der einzige Text, den der Bericht wörtlich enthält, weil du ihn genau dafür schreibst. Geheimnisse werden geschwärzt."""
        t, _ = briefing.mask(_txt(text, 1500))
        if not t.strip():
            raise ValueError("Der Wunsch ist leer.")
        tr = [_txt(x, 80) for x in list(trail or [])[-8:]]
        return self.add_batch(sess, [{"k": "wish", "v": view, "t": "wunsch", "ts": now or time.time(), "e": {"text": t, "trail": tr, "ver": _txt(version, 20)}}], 0, now)

    def clear(self):
        with self.lock:
            c = self._conn()
            try:
                n = c.execute("delete from ux_event").rowcount
                c.commit()
                return n
            finally:
                c.close()

    def events(self, since):
        c = self._conn()
        try:
            out = []
            for r in c.execute("select * from ux_event where ts >= ? order by ts, id", (since,)):
                d = dict(r)
                try:
                    d["extra"] = json.loads(d["extra"]) if d["extra"][:1] in ("{", "[") else d["extra"]
                except ValueError:
                    pass
                out.append(d)
            return out
        finally:
            c.close()

    def count(self):
        c = self._conn()
        try:
            r = c.execute("select count(*), min(ts) from ux_event").fetchone()
            return {"events": r[0], "since": r[1]}
        finally:
            c.close()


# ------------------------------------------------------------------ Auswertung
def _median(xs):
    xs = sorted(xs)
    return xs[len(xs) // 2] if xs else None


CLOSE_RE = re.compile(r"schlie|close|abbrech|×|esc$", re.I)


def analyse(evs, now=None):
    now = now or time.time()
    by_sess = defaultdict(list)
    for e in evs:
        by_sess[e["sess"]].append(e)
    clicks = [e for e in evs if e["kind"] == "click"]
    dead = [e for e in evs if e["kind"] == "dead"]
    # aktive Zeit: Abstände unter 2 min zählen
    active = 0.0
    view_time = Counter()
    trans = Counter()
    for s, es in by_sess.items():
        es.sort(key=lambda e: e["ts"])
        cur = None
        for a, b in zip(es, es[1:]):
            gap = b["ts"] - a["ts"]
            if gap < 120:
                active += gap
                view_time[a["view"] or "?"] += gap
        for e in es:
            if e["kind"] == "view":
                if cur and cur != e["target"]:
                    trans["%s → %s" % (cur, e["target"])] += 1
                cur = e["target"]
    # Aktionen
    act = defaultdict(lambda: {"n": 0, "hes": [], "views": Counter(), "keys": 0})
    for e in clicks:
        a = act[e["target"]]
        a["n"] += 1
        a["views"][e["view"]] += 1
        h = (e["extra"] or {}).get("h") if isinstance(e["extra"], dict) else None
        if isinstance(h, (int, float)) and 0 < h < 60000:
            a["hes"].append(h)
    keys = Counter(e["target"] for e in evs if e["kind"] == "key")
    typed = Counter()
    for e in evs:
        if e["kind"] == "type":
            n = (e["extra"] or {}).get("n", 1) if isinstance(e["extra"], dict) else 1
            typed[e["target"]] += int(n or 1)
    # Wutklicks: 3+ Klicks aufs gleiche Ziel in 1.5 s
    rage = Counter()
    for s, es in by_sess.items():
        cs = [e for e in es if e["kind"] in ("click", "dead")]
        i = 0
        while i < len(cs):
            j = i
            while j + 1 < len(cs) and cs[j + 1]["target"] == cs[i]["target"] and cs[j + 1]["ts"] - cs[i]["ts"] <= 1.5:
                j += 1
            if j - i >= 2:
                rage[cs[i]["target"]] += 1
            i = j + 1
    # Dialoge: aufgegangen und ohne Aktion darin wieder zu
    dlg = defaultdict(lambda: {"open": 0, "abandoned": 0, "secs": [], "first": []})
    for s, es in by_sess.items():
        opened = {}
        acted = defaultdict(bool)
        for e in es:
            if e["kind"] == "dialog":
                state = (e["extra"] if isinstance(e["extra"], str) else (e["extra"] or {}).get("s")) or ""
                if state == "open":
                    opened[e["target"]] = e["ts"]
                    acted[e["target"]] = False
                    dlg[e["target"]]["open"] += 1
                elif state == "close" and e["target"] in opened:
                    dlg[e["target"]]["secs"].append(e["ts"] - opened.pop(e["target"]))
                    if not acted[e["target"]]:
                        dlg[e["target"]]["abandoned"] += 1
            elif e["kind"] == "click" and e["ctx"] in opened and not CLOSE_RE.search(e["target"]):
                if not acted[e["ctx"]]:                    # 0.47: Zeit bis zur ersten Aktion nach dem Öffnen
                    dlg[e["ctx"]]["first"].append(e["ts"] - opened[e["ctx"]])
                acted[e["ctx"]] = True
    # Maus
    mouse = defaultdict(lambda: {"dist": 0.0, "grid": Counter()})
    for e in evs:
        if e["kind"] == "move" and isinstance(e["extra"], dict):
            m = mouse[e["view"] or "?"]
            m["dist"] += float(e["extra"].get("d") or 0)
            for k, n in (e["extra"].get("g") or {}).items():
                m["grid"][k] += int(n)
    for e in clicks + dead:
        if e["x"] is not None:
            mouse[e["view"] or "?"]["clicks"] = mouse[e["view"] or "?"].get("clicks", 0) + 1
    envs = [e["extra"] for e in evs if e["kind"] == "env" and isinstance(e["extra"], dict)]
    errors = Counter(e["target"] for e in evs if e["kind"] == "error")
    ver = {}
    for e in evs:
        if e["kind"] == "env" and isinstance(e["extra"], dict) and e["extra"].get("ver"):
            ver[e["sess"]] = str(e["extra"]["ver"])
    versions = Counter(ver.values())
    fails = Counter()
    for e in evs:
        if e["kind"] == "fail":
            fails[(e["target"], (e["extra"] or {}).get("m", "") if isinstance(e["extra"], dict) else "")] += 1
    slow = defaultdict(list)
    for e in evs:
        if e["kind"] == "slow" and isinstance(e["extra"], dict) and isinstance(e["extra"].get("ms"), (int, float)):
            slow[e["target"]].append(e["extra"]["ms"])
    helps = Counter(e["target"] for e in evs if e["kind"] == "help")
    linger = defaultdict(list)                         # 0.47
    for e in evs:
        if e["kind"] == "linger" and isinstance(e["extra"], dict) and isinstance(e["extra"].get("ms"), (int, float)):
            linger[(e["target"], e["ctx"])].append(e["extra"]["ms"])
    scroll = defaultdict(lambda: {"n": 0, "max": []})
    for e in evs:
        if e["kind"] == "scroll" and isinstance(e["extra"], dict):
            scroll[e["target"]]["n"] += int(e["extra"].get("n") or 1)
            scroll[e["target"]]["max"].append(float(e["extra"].get("max") or 0))
    selects = Counter((e["target"], e["ctx"]) for e in evs if e["kind"] == "select")
    copies = Counter(e["target"] for e in evs if e["kind"] == "copy")
    offered = set()
    for x in envs:
        offered |= {str(v) for v in x.get("views") or []}
    seen = {e["target"] for e in evs if e["kind"] == "view"} | {e["view"] for e in evs if e["view"]}
    wishes = [{"ts": e["ts"], "view": e["view"], "text": (e["extra"] or {}).get("text", ""), "trail": (e["extra"] or {}).get("trail") or [],
               "ver": (e["extra"] or {}).get("ver", "")} for e in evs if e["kind"] == "wish" and isinstance(e["extra"], dict)]
    return {"sessions": len(by_sess), "events": len(evs), "active_min": round(active / 60), "views": view_time, "transitions": trans,
            "actions": act, "dead": dead, "rage": rage, "keys": keys, "typed": typed, "dialogs": dlg, "mouse": mouse, "envs": envs, "errors": errors,
            "versions": versions, "sess_ver": ver, "fails": fails, "slow": slow, "helps": helps, "unused": sorted(offered - seen), "wishes": wishes,
            "linger": linger, "scroll": scroll, "selects": selects, "copies": copies,
            "first": min((e["ts"] for e in evs), default=None), "last": max((e["ts"] for e in evs), default=None)}


def heat(grid, w=GRID_W, h=GRID_H):
    mx = max(grid.values(), default=0)
    if not mx:
        return []
    out = []
    for y in range(h):
        row = ""
        for x in range(w):
            n = grid.get("%d,%d" % (x, y), 0)
            row += SHADES[min(len(SHADES) - 1, int(round((len(SHADES) - 1) * (n / mx) ** 0.5)))] if n else " "
        out.append("|" + row + "|")
    return out


def hints(a):
    """Ein paar automatische Beobachtungen. Keine Urteile, nur Auffälligkeiten mit Zahlen."""
    out = []
    dead_t = Counter((e["view"], e["target"]) for e in a["dead"])
    for (v, t), n in dead_t.most_common(3):
        if n >= 3:
            out.append("%d tote Klicks auf «%s» in %s: sieht klickbar aus, ist es nicht." % (n, t, v or "?"))
    for t, n in a["rage"].most_common(3):
        out.append("%d× Wutklick auf «%s»: reagiert zu langsam oder unklar." % (n, t))
    slow = [(t, _median(x["hes"]), x["n"]) for t, x in a["actions"].items() if len(x["hes"]) >= 3]
    for t, m, n in sorted(slow, key=lambda z: -z[1])[:3]:
        if m and m >= 1500:
            out.append("Vor «%s» wird lange gezögert (Median %.1f s bei %d Klicks): schwer zu finden oder unklar beschriftet." % (t, m / 1000.0, n))
    for d, x in a["dialogs"].items():
        if x["open"] >= 3 and x["abandoned"] / float(x["open"]) >= 0.5:
            out.append("Dialog %s geht oft ohne Aktion wieder zu (%d von %d)." % (d, x["abandoned"], x["open"]))
    for t, n in a["transitions"].most_common(4):
        back = " → ".join(reversed(t.split(" → ")))
        if n >= 5 and a["transitions"].get(back, 0) >= 5:
            out.append("Oft hin und her: %s (%d×) und zurück (%d×). Gehört die Information zusammen?" % (t, n, a["transitions"][back]))
            break
    for (t, c), ms in sorted(a.get("linger", {}).items(), key=lambda kv: -len(kv[1]))[:2]:
        if len(ms) >= 4:
            out.append("«%s»%s: %d× lange angesehen und nicht geklickt (Median %.1f s). Unklar, ob klickbar oder was es tut?" % (t, (" in " + c) if c else "", len(ms), _median(ms) / 1000.0))
    for (t, c), n in a.get("selects", Counter()).most_common(1):
        if n >= 3:
            out.append("%d× Text markiert bei «%s»%s. Fehlt dort ein Kopieren-Knopf?" % (n, t, (" in " + c) if c else ""))
    for t, x in sorted(a.get("scroll", {}).items(), key=lambda kv: -kv[1]["n"])[:2]:
        if x["n"] >= 6 and _median(x["max"]) >= 0.85:
            out.append("In «%s» wird oft bis fast ganz unten gescrollt (%d×). Steht das Wichtige zu weit unten?" % (t, x["n"]))
    for d, x in a["dialogs"].items():
        if len(x.get("first") or []) >= 3 and _median(x["first"]) >= 4:
            out.append("In %s dauert es im Median %.0f s bis zur ersten Aktion: Ist klar, was dort zu tun ist?" % (d, _median(x["first"])))
    if a["errors"]:
        out.append("%d JavaScript-Fehler, siehe unten." % sum(a["errors"].values()))
    for (t, m), n in a.get("fails", Counter()).most_common(2):
        if n >= 3:
            out.append("%d× dieselbe Fehlermeldung bei %s: «%s». Lässt sie sich vermeiden oder klarer sagen, was zu tun ist?" % (n, t, m))
    for t, ms in sorted(a.get("slow", {}).items(), key=lambda kv: -len(kv[1]))[:2]:
        if len(ms) >= 3:
            out.append("%s antwortet oft langsam (%d× über %.1f s, Median %.1f s)." % (t, len(ms), SLOW_MS / 1000.0, _median(ms) / 1000.0))
    return out


def latest_only(evs, a):
    """Ereignisse nur aus Sitzungen der neuesten Version (wenn mehrere Versionen im Zeitraum liegen)."""
    if len(a["versions"]) < 2:
        return None, ""
    def key(v):
        return tuple(int(x) if x.isdigit() else 0 for x in v.split("."))
    newest = max(a["versions"], key=key)
    keep = {s for s, v in a["sess_ver"].items() if v == newest}
    return [e for e in evs if e["sess"] in keep], newest


def agents_md(runs, since, now=None):
    """0.47: Agenten-Läufe im Zeitraum aus tinyops selbst: je Phase wie viele, wie lange, wie oft fehlgeschlagen, und wie lange ein
    fertiger Lauf auf dich gewartet hat (bis zum nächsten Lauf in der Kette oder deiner Freigabe)."""
    now = now or time.time()
    rs = [r for r in runs if (r.get("created") or 0) >= since]
    if not rs:
        return []
    by_id = {r["id"]: r for r in runs}
    ph = defaultdict(lambda: {"n": 0, "secs": [], "bad": 0, "wait": []})
    agent_n = Counter()
    waiting = 0
    for r in rs:
        p = ph[r.get("phase") or "develop"]
        p["n"] += 1
        agent_n[r.get("agent") or "?"] += 1
        if r.get("started") and r.get("finished"):
            p["secs"].append(r["finished"] - r["started"])
        if r.get("status") in ("fehlgeschlagen", "abgelaufen", "verloren"):
            p["bad"] += 1
        nxt = by_id.get(int(r["next_run"])) if str(r.get("next_run") or "").isdigit() else None
        if r.get("finished") and nxt and nxt.get("created"):
            p["wait"].append(max(0, nxt["created"] - r["finished"]))
        elif r.get("status") == "fertig" and not r.get("gate") and not nxt:
            waiting += 1
    lab = {"plan": "Planen", "develop": "Entwickeln", "review": "Review", "test": "Test"}

    def fm(x):
        return "–" if x is None else ("%d min" % round(x / 60) if x < 5400 else "%.1f h" % (x / 3600.0))
    L = ["## Agenten-Läufe (aus tinyops)", "| Phase | Läufe | Dauer Median | fehlgeschlagen | wartete auf dich (Median) |", "|---|---|---|---|---|"]
    for k in ("plan", "develop", "review", "test"):
        if k in ph:
            x = ph[k]
            L.append("| %s | %d | %s | %d | %s |" % (lab[k], x["n"], fm(_median(x["secs"])), x["bad"], fm(_median(x["wait"]))))
    L += ["", "Je Agent: " + ", ".join("%s %d" % kv for kv in agent_n.most_common()), "Fertig, aber noch ohne Freigabe und ohne nächsten Lauf: %d" % waiting, ""]
    return L


def features_md(audit_rows, since, labels=None):
    """0.47: welche Funktionen du laut Verlauf benutzt hast (Aktion und Anzahl, ohne Ziele)."""
    c = Counter(r.get("action") for r in audit_rows if (r.get("ts") or 0) >= since and r.get("ok"))
    if not c:
        return []
    labels = labels or {}
    return ["## Funktionen (aus dem Verlauf)"] + [", ".join("%s %d×" % (labels.get(k, k), n) for k, n in c.most_common(24)), ""]


def report_md(a, days, version, cur=None, cur_ver="", extra=None):
    from datetime import datetime
    f = lambda ts: datetime.fromtimestamp(ts).strftime("%d.%m. %H:%M") if ts else "–"
    L = ["# tinyops UI-Nutzung %s" % version, "",
         "Lokal erfasst, %s bis %s (letzte %d Tage): %d Sitzungen, etwa %d aktive Minuten, %d Ereignisse." % (f(a["first"]), f(a["last"]), days, a["sessions"], a["active_min"], a["events"]),
         "Keine Eingaben, keine Ticket-Titel. Ziel: die Oberfläche verbessern.", ""]
    if a.get("versions"):
        L += ["Versionen: " + ", ".join("%s (%d Sitzung%s)" % (v, n, "" if n == 1 else "en") for v, n in sorted(a["versions"].items())), ""]
    if extra:
        L += list(extra)
    if a.get("wishes"):
        L += ["## Wünsche an tinyops (wörtlich, von dir geschrieben)"]
        for w in a["wishes"]:
            L.append("- [%s, %s%s] %s" % (f(w["ts"]), w["view"] or "?", ", " + w["ver"] if w["ver"] else "", w["text"].replace("\n", " ")))
            if w["trail"]:
                L.append("  zuvor: " + " → ".join(w["trail"]))
        L.append("")
    if a["envs"]:
        sizes = Counter("%s×%s" % (e.get("w"), e.get("h")) for e in a["envs"])
        L.append("Fenster: " + ", ".join("%s (%d×)" % kv for kv in sizes.most_common(4)) + "; Pixeldichte " + ", ".join(sorted({str(e.get("dpr")) for e in a["envs"]})))
        L.append("")
    h = hints(cur or a)
    if h:
        L += ["## Auffällig" + (" (nur Sitzungen mit %s)" % cur_ver if cur else "")] + ["- " + x for x in h] + [""]
    if a["views"]:
        tot = float(sum(a["views"].values())) or 1.0
        L += ["## Ansichten (Anteil aktive Zeit)"] + ["- %s: %d %% (%d min)" % (v, round(100 * s / tot), round(s / 60)) for v, s in a["views"].most_common()] + [""]
    if a["transitions"]:
        L += ["## Wechsel (häufigste)"] + ["- %s: %d×" % kv for kv in a["transitions"].most_common(8)] + [""]
    if a["actions"]:
        L += ["## Aktionen (Klicks)", "| Ziel | Klicks | Zögern Median | Ansichten |", "|---|---|---|---|"]
        for t, x in sorted(a["actions"].items(), key=lambda kv: -kv[1]["n"])[:30]:
            m = _median(x["hes"])
            L.append("| %s | %d | %s | %s |" % (t.replace("|", "/"), x["n"], ("%.1f s" % (m / 1000.0)) if m else "–", ", ".join("%s %d" % kv for kv in x["views"].most_common(3))))
        L.append("")
    if a["dead"]:
        dc = Counter((e["view"], e["target"], e.get("ctx") or "") for e in a["dead"])
        L += ["## Tote Klicks (ins Leere)"] + ["- %s in %s%s: %d×" % (t, v or "?", (" / " + c) if c else "", n) for (v, t, c), n in dc.most_common(14)] + [""]
    if a["rage"]:
        L += ["## Wutklicks (3+ Klicks in 1.5 s)"] + ["- %s: %d×" % kv for kv in a["rage"].most_common(8)] + [""]
    if a["keys"]:
        L += ["## Tasten (ausserhalb von Feldern)"] + [", ".join("%s %d×" % kv for kv in a["keys"].most_common(16)), ""]
    if a["typed"]:
        L += ["## Eingaben (nur Anzahl Tasten, kein Inhalt)"] + ["- %s: %d" % kv for kv in a["typed"].most_common(8)] + [""]
    if a["dialogs"]:
        L += ["## Dialoge und Panels", "| Dialog | geöffnet | ohne Aktion zu | Dauer Median | erste Aktion nach |", "|---|---|---|---|---|"]
        for d, x in sorted(a["dialogs"].items(), key=lambda kv: -kv[1]["open"]):
            m, f1 = _median(x["secs"]), _median(x.get("first") or [])
            L.append("| %s | %d | %d | %s | %s |" % (d, x["open"], x["abandoned"], ("%d s" % m) if m is not None else "–", ("%.1f s" % f1) if f1 is not None else "–"))
        L.append("")
    lg = sorted(a.get("linger", {}).items(), key=lambda kv: -len(kv[1]))[:10]
    if lg:
        L += ["## Lange angesehen, nicht geklickt (ab 1.2 s)", "| Ziel | wo | wie oft | Median |", "|---|---|---|---|"]
        L += ["| %s | %s | %d | %.1f s |" % (t, c or "–", len(ms), _median(ms) / 1000.0) for (t, c), ms in lg] + [""]
    sc = sorted(a.get("scroll", {}).items(), key=lambda kv: -kv[1]["n"])[:8]
    if sc:
        L += ["## Gescrollt (wie oft, wie tief im Median)"] + ["- %s: %d×, bis %d %%" % (t, x["n"], round(100 * (_median(x["max"]) or 0))) for t, x in sc] + [""]
    if a.get("selects"):
        L += ["## Text markiert (nur wo, nie der Text)"] + ["- %s%s: %d×" % (t, (" in " + c) if c else "", n) for (t, c), n in a["selects"].most_common(8)] + [""]
    if a.get("copies"):
        L += ["## Kopiert"] + [", ".join("%s %d×" % kv for kv in a["copies"].most_common(12)), ""]
    mv = sorted(a["mouse"].items(), key=lambda kv: -kv[1]["dist"])
    if mv:
        L += ["## Maus (Weg in Bildschirmbreiten, Verteilung %d × %d, dunkel = oft)" % (GRID_W, GRID_H)]
        for v, m in mv[:4]:
            L.append("%s: %.0f Bildschirmbreiten Weg, %d Klicks" % (v, m["dist"], m.get("clicks", 0)))
            hm = heat(m["grid"])
            if hm:
                L += ["```"] + hm + ["```"]
        L.append("")
    if a["errors"]:
        L += ["## JavaScript-Fehler"] + ["- %s: %d×" % kv for kv in a["errors"].most_common(8)] + [""]
    if a.get("fails"):
        L += ["## Fehlermeldungen, die das Panel gezeigt hat (Vorlage, ohne Einzelheiten)"] + ["- %s: «%s» %d×" % (t, m, n) for (t, m), n in a["fails"].most_common(12)] + [""]
    if a.get("slow"):
        L += ["## Langsame Antworten (über %.1f s)" % (SLOW_MS / 1000.0)] + ["- %s: %d×, Median %.1f s, max %.1f s" % (t, len(ms), _median(ms) / 1000.0, max(ms) / 1000.0)
                                                                          for t, ms in sorted(a["slow"].items(), key=lambda kv: -len(kv[1]))[:10]] + [""]
    if a.get("helps"):
        L += ["## Hilfe aufgeklappt"] + [", ".join("%s %d×" % kv for kv in a["helps"].most_common(12)), ""]
    if a.get("unused"):
        L += ["## Im Zeitraum nie geöffnet"] + [", ".join(a["unused"]), ""]
    return "\n".join(L).strip() + "\n"
