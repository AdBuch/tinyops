"""Pipeline (2026.49.4): Roadmap mit deinen Prioritäten und der Wochenbericht, den tinyops freitags in dein privates Repo legt.

Der Ablauf dahinter (docs/PIPELINE.md): Freitagabend schickt tinyops den Bericht; Sonntagabend baut Claude das oberste Feature, Codex
prüft, Montagmorgen kommt das Release; Dienstagabend und Mittwochmorgen dasselbe für das Refactoring.

Reine Funktionen: Roadmap aus docs/roadmap.json plus deinem Stand, Woche und Fälligkeit, Bericht als Markdown und JSON, Fehler aus dem Log,
Hochladen über ein hineingereichtes git. Schreiben nach aussen nur in `push`, nur Branch `bericht/<jahr>-<kw>`, nur in das eingetragene Repo.
"""
import base64
import json
import re
import time
from datetime import datetime, timedelta
from pathlib import Path

LANES = ("feature", "refactoring")
LANE_L = {"feature": "Feature", "refactoring": "Refactoring"}
REPO_RE = re.compile(r"^[A-Za-z0-9_.-]{1,100}/[A-Za-z0-9_.-]{1,100}$")
BRANCH_PREFIX = "bericht/"
WEEKDAYS = ("Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag")


def cfg(c):
    f = (c or {}).get("feedback") or {}
    wd, hr = f.get("weekday", 4), f.get("hour", 18)
    return {"enabled": bool(f.get("enabled")), "repo": str(f.get("repo") or "").strip(),
            "weekday": wd if isinstance(wd, int) and 0 <= wd <= 6 else 4, "hour": hr if isinstance(hr, int) and 0 <= hr <= 23 else 18,
            "include": {k: bool((f.get("include") or {}).get(k, True)) for k in ("usage", "qa", "errors", "roadmap")}}


def clean_cfg(b, errors):
    repo = str(b.get("repo") or "").strip()
    if repo.startswith("https://github.com/"):
        repo = repo[len("https://github.com/"):].rstrip("/").removesuffix(".git")
    if repo and not REPO_RE.match(repo):
        errors["feedback.repo"] = "Als «besitzer/name», z. B. AdBuch/tinyops-feedback."
    if b.get("enabled") and not repo:
        errors["feedback.repo"] = "Ohne Repo lässt sich nichts senden."
    try:
        wd, hr = int(b.get("weekday", 4)), int(b.get("hour", 18))
    except (TypeError, ValueError):
        wd, hr = -1, -1
    if not (0 <= wd <= 6 and 0 <= hr <= 23):
        errors["feedback.when"] = "Tag 0 (Montag) bis 6 (Sonntag), Stunde 0 bis 23."
    inc = b.get("include") or {}
    return {"enabled": bool(b.get("enabled")), "repo": repo, "weekday": wd, "hour": hr,
            "include": {k: bool(inc.get(k, True)) for k in ("usage", "qa", "errors", "roadmap")}}


# -- Woche
def week_of(ts):
    y, w, _ = datetime.fromtimestamp(ts).isocalendar()
    return y, w


def label(y, w):
    return "%d-%02d" % (y, w)


def due_week(now, weekday, hour):
    """Welche Woche als Nächstes fällig ist: diese, sobald ihr Sendetag und ihre Stunde erreicht sind, sonst die vorige.
    So geht ein verpasster Freitag (Rechner aus) am Montag noch für die alte Woche raus."""
    d = datetime.fromtimestamp(now)
    monday = datetime(d.year, d.month, d.day) - timedelta(days=d.weekday())
    send_at = monday + timedelta(days=weekday, hours=hour)
    if d < send_at:                                   # diese Woche noch nicht dran: die vorige, mit ihrem Sendezeitpunkt
        send_at -= timedelta(days=7)
    y, w, _ = send_at.isocalendar()
    return label(y, w), send_at.timestamp()


# -- Roadmap
def load_doc(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def load_items(path):
    return parse_items(load_doc(path))


def parse_questions(data):
    """2026.49.7: offene Fragen der Pipeline an dich (docs/roadmap.json → questions). tinyops zeigt sie, deine Antwort geht mit dem Bericht."""
    out = []
    for q in (data or {}).get("questions") or []:
        if isinstance(q, dict) and q.get("id") and q.get("text") and q.get("status", "open") in ("open", "answered", "closed"):
            out.append({"id": str(q["id"])[:40], "text": str(q["text"])[:600], "item": str(q.get("item") or "")[:40],
                        "options": [str(o)[:120] for o in (q.get("options") or [])][:6], "hint": str(q.get("hint") or "")[:400],
                        "status": q.get("status", "open"), "asked": str(q.get("asked") or "")[:20]})
    return out


def parse_items(data):
    out = []
    for it in (data or {}).get("items") or []:
        if isinstance(it, dict) and it.get("id") and it.get("lane") in LANES and it.get("title"):
            out.append({"id": str(it["id"])[:40], "lane": it["lane"], "title": str(it["title"])[:160], "summary": str(it.get("summary") or "")[:600],
                        "plan": str(it.get("plan") or "")[:30], "status": it.get("status") if it.get("status") in ("open", "done", "blocked", "running") else "open",
                        "blocked": str(it.get("blocked") or "")[:300], "ref": str(it.get("ref") or "")[:200], "small": bool(it.get("small")),
                        "fix": bool(it.get("fix")),
                        "wishes": [str(w)[:40] for w in (it.get("wishes") or [])][:20]})
    return out


def roadmap_view(items, state):
    """Lanes in deiner Reihenfolge: zuerst, was du sortiert hast, dann neue Punkte aus der Roadmap in ihrer Reihenfolge; «später» unten.
    state: {order: {lane: [ids]}, notes: {id: text}, later: [ids], wishes: [{id, lane, title, note}]}."""
    state = state or {}
    notes, later = state.get("notes") or {}, set(state.get("later") or [])
    wishes = [dict(w, summary="", plan="", status="open", blocked="", ref="", wish=True) for w in state.get("wishes") or []
              if w.get("lane") in LANES and w.get("id") and w.get("title")]
    all_items = items + wishes
    lanes = {}
    for lane in LANES:
        mine = [i for i in all_items if i["lane"] == lane]
        by = {i["id"]: i for i in mine}
        order = [x for x in (state.get("order") or {}).get(lane, []) if x in by]
        new = [i["id"] for i in mine if i["id"] not in order]
        # 2026.49.7: neue kleine Stücke und Korrekturen aus dem Bericht gleich nach oben, alles andere Neue unten
        # Einmal von dir einsortiert, gilt deine Reihenfolge.
        order = [x for x in new if by[x].get("fix")] + [x for x in new if by[x].get("small") and not by[x].get("fix")] + order + \
            [x for x in new if not (by[x].get("fix") or by[x].get("small"))]
        rows = [dict(by[x], note=notes.get(x, ""), later=x in later) for x in order]
        live = [r for r in rows if not r["later"] and r["status"] != "done"]
        lanes[lane] = live + [r for r in rows if r["later"] and r["status"] != "done"] + [r for r in rows if r["status"] == "done"]
    return lanes


def next_up(lanes, lane):
    """Das oberste offene, nicht zurückgestellte und nicht blockierte Stück einer Lane (was die Pipeline als Nächstes baut)."""
    for r in lanes.get(lane) or []:
        if r["status"] in ("open", "running") and not r["later"]:
            return r
    return None


def clean_state(b, known):
    """Was die Oberfläche schickt, auf bekannte Punkte, eigene Wünsche und vernünftige Längen begrenzt."""
    wishes = []
    for w in (b.get("wishes") or [])[:40]:
        if isinstance(w, dict) and w.get("lane") in LANES and str(w.get("title") or "").strip():
            wid = str(w.get("id") or "") if str(w.get("id") or "").startswith("w-") else "w-%d" % int(time.time() * 1000 + len(wishes))
            wishes.append({"id": wid[:40], "lane": w["lane"], "title": str(w["title"]).strip()[:160]})
    ids = set(known) | {w["id"] for w in wishes}
    order = {lane: [str(x) for x in ((b.get("order") or {}).get(lane) or []) if str(x) in ids][:200] for lane in LANES}
    notes = {str(k): str(v).strip()[:1000] for k, v in (b.get("notes") or {}).items() if str(k) in ids and str(v).strip()}
    later = [str(x) for x in (b.get("later") or []) if str(x) in ids][:200]
    return {"order": order, "notes": notes, "later": later, "wishes": wishes}


# -- Fehler aus dem Log
LOG_LINE = re.compile(r"^(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d) (WARNING|ERROR|CRITICAL)\s+(\S+): (.*)$")


def log_problems(text, since, limit=40):
    """Warnungen und Fehler seit `since`, gleiche Meldungen (Zahlen und Keys ersetzt) zusammengefasst, häufigste zuerst."""
    seen = {}
    for ln in (text or "").splitlines():
        m = LOG_LINE.match(ln)
        if not m:
            continue
        try:
            ts = datetime.strptime(m.group(1), "%Y-%m-%d %H:%M:%S").timestamp()
        except ValueError:
            continue
        if ts < since:
            continue
        msg = re.sub(r"\b([A-Z][A-Z0-9]+-\d+|\d+|[0-9a-f]{8,40})\b", "#", m.group(4))[:200]
        k = (m.group(2), m.group(3), msg)
        e = seen.setdefault(k, {"level": m.group(2), "where": m.group(3), "text": msg, "count": 0, "last": ""})
        e["count"] += 1
        e["last"] = m.group(1)
    return sorted(seen.values(), key=lambda e: (-e["count"], e["text"]))[:limit]


# -- Bericht
def build_report(week, version, now, lanes=None, qa_md="", qa_counts=None, usage_md="", problems=None, questions=None, wishes=None):
    """Markdown für Menschen, JSON für die Pipeline. Teile, die fehlen (ausgeschaltet), stehen nicht drin."""
    data = {"schema": "tinyops.weekly/1", "week": week, "version": version, "created": datetime.fromtimestamp(now).strftime("%Y-%m-%d %H:%M"),
            "next": {}, "roadmap": None, "qa": qa_counts, "problems": problems, "questions": questions, "wishes": wishes}
    md = ["# Wochenbericht tinyops %s" % week, "", "Version %s, erstellt %s. Für die Pipeline (docs/PIPELINE.md); `bericht.json` enthält dasselbe für Maschinen." % (
        version, data["created"]), ""]
    if lanes is not None:
        data["roadmap"] = {lane: [{k: r[k] for k in ("id", "title", "status", "plan", "note", "later") if k in r} | ({"wish": True} if r.get("wish") else {})
                                  for r in lanes[lane]] for lane in LANES}
        md += ["## Roadmap, deine Reihenfolge", ""]
        for lane in LANES:
            nx = next_up(lanes, lane)
            data["next"][lane] = nx["id"] if nx else None
            md += ["### %s" % LANE_L[lane], ""]
            for i, r in enumerate([r for r in lanes[lane] if r["status"] != "done"], 1):
                flag = " (später)" if r["later"] else " (blockiert: %s)" % r["blocked"] if r["status"] == "blocked" and r.get("blocked") else ""
                md.append("%d. **%s** `%s`%s%s%s" % (i, r["title"], r["id"], " · " + r["plan"] if r.get("plan") else "", flag, " · dein Wunsch" if r.get("wish") else ""))
                if r.get("note"):
                    md.append("   - Deine Notiz: %s" % r["note"].replace("\n", " "))
            md.append("")
    if questions:
        md += ["## Deine Antworten auf offene Fragen", ""]
        for q in questions:
            md.append("- `%s` %s" % (q["id"], q["text"]))
            md.append("  - **Antwort:** %s" % (q.get("answer") or "(noch keine)").replace("\n", " "))
        md.append("")
    if wishes is not None:
        md += ["## Deine Wünsche (30 Tage, mit Kennung; die Pipeline baut sie in die Roadmap ein)", ""]
        md += ["- `%s` (%s, %s): %s" % (w["id"], w["date"], w.get("view") or "", w["text"].replace("\n", " ")) for w in wishes] or ["Keine."]
        md.append("")
    if qa_counts is not None:
        md += ["## Prüfliste", "", "%(ok)d ok, %(fail)d Fehler, %(skip)d übersprungen, %(open)d offen (von Hand)." % qa_counts, ""]
        if qa_md.strip():
            md += [demote(qa_md.strip()), ""]
    if problems is not None:
        md += ["## Warnungen und Fehler im Log (7 Tage)", ""]
        md += ["- %s ×%d `%s`: %s (zuletzt %s)" % (p["level"], p["count"], p["where"], p["text"], p["last"]) for p in problems] or ["Keine."]
        md.append("")
    if usage_md.strip():
        md += ["## Nutzung (7 Tage)", "", demote(usage_md.strip()), ""]
    return "\n".join(md) + "\n", data


def demote(md):
    """Überschriften eines eingebetteten Berichts eine Ebene tiefer, damit sie unter den Abschnitt des Wochenberichts passen."""
    return re.sub(r"^(#{1,5}) ", lambda m: "#" + m.group(1) + " ", md, flags=re.M)


def wish_list(wishes):
    """Wünsche aus der Nutzung mit stabiler Kennung (aus der Zeit), damit die Pipeline weiss, welche sie schon eingebaut hat."""
    out, seen = [], set()
    for w in sorted(wishes or [], key=lambda w: w.get("ts") or 0):
        t = str(w.get("text") or "").strip()
        if t:
            wid = "wunsch-" + datetime.fromtimestamp(w.get("ts") or 0).strftime("%Y%m%d%H%M")
            while wid in seen:
                wid += "b"
            seen.add(wid)
            out.append({"id": wid, "date": datetime.fromtimestamp(w.get("ts") or 0).strftime("%Y-%m-%d %H:%M"),
                        "view": str(w.get("view") or "")[:30], "version": str(w.get("ver") or "")[:20], "text": t[:2000]})
    return out


# -- Hochladen
def auth_env(token):
    """Zugang für git über Umgebungsvariablen (nicht in der Befehlszeile, nicht in einer Datei)."""
    basic = base64.b64encode(("x-access-token:%s" % token).encode()).decode()
    return {"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "http.https://github.com/.extraheader", "GIT_CONFIG_VALUE_0": "AUTHORIZATION: basic " + basic,
            "GIT_TERMINAL_PROMPT": "0"}


def push(git, workdir, repo, week, files, token, record=None):
    """Legt `files` ({name: text}) als Commit auf `bericht/<woche>` in https://github.com/<repo> (auf den bisherigen Stand der Woche, wenn es ihn gibt).
    git(args, cwd, env) → (rc, out, err). Nur dieses Repo, nur dieser Branch; kein --force."""
    if not REPO_RE.match(repo or ""):
        raise ValueError("Repo als «besitzer/name».")
    url, br = "https://github.com/%s.git" % repo, BRANCH_PREFIX + week
    env = auth_env(token)
    wd = Path(workdir)
    wd.mkdir(parents=True, exist_ok=True)
    run = lambda *a: git(list(a), str(wd), env)       # noqa: E731
    run("init", "-q")
    run("config", "user.name", "tinyops")
    run("config", "user.email", "tinyops@localhost")
    if record:
        record("GIT", "fetch")
    rc, _, _ = run("fetch", "-q", "--depth", "1", url, "refs/heads/" + br)
    run("checkout", "-q", "--detach", "FETCH_HEAD") if rc == 0 else run("checkout", "-q", "--orphan", "bericht")
    for name, text in files.items():
        (wd / name).write_text(text, encoding="utf-8")
    run("add", "-A")
    rc, _, err = run("commit", "-q", "-m", "Wochenbericht %s" % week)
    if rc:
        raise RuntimeError("Commit: %s" % err.strip()[:200])
    if record:
        record("GIT", "push")
    rc, _, err = run("push", "-q", url, "HEAD:refs/heads/" + br)
    if rc:
        raise RuntimeError("Hochladen nach %s fehlgeschlagen: %s" % (repo, err.strip()[:300]))
    return br
