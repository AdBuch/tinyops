"""Gespräche zwischen Agenten (2026.53.11, Wunsch vom 30.12.: «lass dies stark werden»; Grenzen aus E31).

Fachbereich Agentenläufe, nur Regeln, ohne App. Ein Agent schreibt mit `tinyops-say` an eine andere Rolle derselben Aufgabe. Jede
Nachricht hat eine Nummer (`<Lauf>.<n>`) und eine Art:

* **Frage:** ohne Antwort kommt der Absender nicht weiter. Die Antwort geht in seine Sitzung zurück, er macht damit weiter.
* **Einwand:** er hält etwas für falsch (Plan, Befund, Umsetzung). Der andere stimmt zu (`--einig`) oder widerspricht mit Grund.
* **Hinweis:** gut zu wissen. Startet nie einen Lauf, geht mit der nächsten Übergabe an diese Rolle mit.

Antworten beziehen sich auf eine Nummer und bilden ein Gespräch. Zugestellt wird im Ablauf von selbst, sonst auf Klick: gebündelt je
Empfänger, nur an Agenten, die gerade nicht arbeiten und Kontingent haben, höchstens `MAX_DELIVER` Zustellungen je Runde. Was sich nach
`MAX_TURNS` Beiträgen nicht klärt, wird deine Entscheidung. Geklärtes bekommt jede Rolle, die später startet, als Vorgabe mit.

Ein Lauf, der nur antwortet, ist kein Schritt des Ablaufs (`steps`). Ändert er dabei Code oder Befunde, zählt er.
Gespeichert ist alles in den Nachrichten der Läufe (Spalte `says`), eine eigene Tabelle gibt es nicht."""
import re

import relay
from common import UserError

KINDS = {"frage": "Frage", "einwand": "Einwand", "hinweis": "Hinweis"}
MAX_DELIVER, MAX_TURNS, MAX_MSG, MAX_BODY = 6, 4, 2500, 7500
HEAD_ONLY = "[tinyops] Gespräch, nur antworten:\n"
HEAD_BACK = "[tinyops] Antwort auf deine Frage:\n"
ORDER = {"coordinate": 0, "plan": 1, "develop": 2, "review": 3, "test": 4}      # so startet der Ablauf die Rollen; rückwärts nur, wer schon einen Lauf hat
PLAN_NEW = "\n\n## Angepasster Plan\n"
HEAD_PLANS = "[tinyops] Pläne abgleichen:\n"
ID = re.compile(r"^[0-9]{1,9}\.[0-9]{1,3}$")
_SEC = re.compile(r"^### Nr\. ([0-9]+\.[0-9]+) · (\S+) von (.+?) \(([^,()]+), Lauf ([0-9]+)\)$", re.M)
OPEN = ("offen", "antwort")                       # hier ist eine Zustellung fällig


# -- Nachrichten und Gespräche
def only_talk(ask):
    """Dieser Lauf wurde nur gestartet, um zu antworten."""
    return str(ask or "").startswith(HEAD_ONLY)


def aside(r):
    """Dieser Lauf gehört zu einem Gespräch: er antwortet nur, oder er nimmt eine Antwort auf."""
    return str(r.get("ask") or "").startswith((HEAD_ONLY, HEAD_BACK))


def plain(r):
    return bool(r) and "ask" in r and not aside(r)


def _items(runs):
    for r in sorted(runs, key=lambda r: r["id"]):
        for i, m in enumerate(relay.load(r.get("says"))):
            yield {"id": "%d.%d" % (r["id"], i), "run": r["id"], "role": r.get("phase") or "develop", "agent": r.get("agent") or "", "to": m["to"], "text": m["text"],
                   "kind": m.get("kind") if m.get("kind") in KINDS else "hinweis", "re": str(m.get("re") or ""), "end": bool(m.get("end")),
                   "sent": [int(x) for x in m.get("sent") or []], "ts": m.get("ts") or 0, "du": m.get("du") or None, "closed": bool(m.get("closed")), "auto": bool(m.get("auto"))}


def _marks(r):
    """Gemeldeter Stand je Kriterium: {Nr.: Stand}."""
    return {c.get("n"): c["state"] for c in (r or {}).get("criteria") or [] if isinstance(c, dict) and c.get("state")}


def _changed(r, prev, head_of):
    """Hat eine reine Antwort am Stand ihrer Rolle etwas geändert? Entwickler und Koordinator: neuer Commit oder anderes Offenes. Reviewer: neue Befunde, oder
    er stimmt einem Einwand zu (`--einig`) und zieht zurück, was er nicht erneut meldet; sonst bleiben seine Befunde gültig, egal was in
    seinem Ordner liegt. Tester: neuer Commit oder ein Kriterium anders beurteilt."""
    phase, prev = r.get("phase") or "develop", prev or {}
    if r.get("findings"):
        return True
    says = r["says"] if isinstance(r.get("says"), list) else relay.load(r.get("says"))
    agreed = any(m.get("end") for m in says)
    if phase == "plan":                           # zugestimmt und den Plan neu geschrieben: der alte gilt nicht mehr
        return agreed and bool(str(r.get("summary") or "").strip()) and r.get("summary") != prev.get("summary")
    if phase == "review":
        return bool(prev.get("findings")) and agreed
    if phase == "test" and any(_marks(prev).get(n) != st for n, st in _marks(r).items()):
        return True
    files = lambda x: (x.get("result") or {}).get("files") or []
    if phase == "coordinate" and files(r) != files(prev):      # auch ein älterer Commit ohne neuen: ob das geht, entscheidet coordinator.decide
        return True
    dirty = lambda x: (x.get("result") or {}).get("dirty") or 0
    return phase in ("develop", "test", "coordinate") and head_of(r) != head_of(prev) or phase in ("develop", "coordinate") and dirty(r) != dirty(prev)


def threads(runs):
    """Alle Gespräche einer Aufgabe, älteste zuerst: {id, kind, from, to, items, state, why}. runs: Läufe mit says und status.
    Zustände: offen (geht an den Empfänger), unterwegs, antwort (geht an den Frager zurück), geklärt, einig, wartet, zugestellt,
    du (deine Entscheidung), zu (von dir geschlossen)."""
    by, out, status = {}, [], {r["id"]: r for r in runs}
    for m in _items(runs):
        t = by.get(m["re"]) if m["re"] else None
        if t is None:                              # neue Nachricht; eine Antwort auf eine unbekannte Nummer steht als eigene da
            t = {"id": m["id"], "kind": "hinweis" if m["re"] else m["kind"], "from": {k: m[k] for k in ("run", "role", "agent")}, "to": m["to"], "items": [], "lost": bool(m["re"])}
            out.append(t)
        elif m["agent"] == t["items"][-1]["agent"] and not m["end"] and len(t["items"]) > 1 and m["run"] == t["items"][-1]["run"]:
            t["items"][-1]["text"] += "\n" + m["text"]          # zweimal geantwortet im selben Lauf: ein Beitrag
            by[m["id"]] = t
            continue
        t["items"].append(m)
        by[m["id"]] = t
    for t in out:
        t["state"], t["why"] = _state(t, status)
    return out


def _state(t, status):
    root, last = t["items"][0], t["items"][-1]
    if root["closed"]:
        return "zu", ""
    if root["du"]:
        return "geklärt", ""
    if last["end"]:                               # eine Frage geht immer zurück; ein Einwand auch, ausser der Entwickler hat zugestimmt: er zeigt es im Code
        back = (t["kind"] == "frage" or t["kind"] == "einwand" and t["to"] != "develop") and len(t["items"]) > 1 and last["agent"] != root["agent"]
        got = [status.get(x) for x in last["sent"]]
        return ("antwort" if back and not got else "unterwegs" if any(r and r.get("status") in relay.BUSY for r in got) else "einig"), ""
    if t["kind"] == "frage" and len(t["items"]) > 1 and last["agent"] != root["agent"] and plain(status.get(last["run"])):
        return "geklärt", ""                      # beim eigenen Schritt beantwortet: der Frager ist längst fertig, die Arbeit läuft damit weiter
    if t["kind"] == "hinweis":
        return ("zugestellt" if root["sent"] else "wartet"), ""
    if last["sent"]:
        got = [status.get(x) for x in last["sent"]]
        if any(r and r.get("status") in relay.BUSY for r in got):
            return "unterwegs", ""
        if t["kind"] == "frage" and len(t["items"]) > 1 and last["agent"] != root["agent"]:
            return "geklärt", ""                  # die Antwort ist beim Frager angekommen
        return "du", "Keine Antwort: %s" % ("der Lauf endete mit «%s»." % got[0]["status"] if got and got[0] and got[0].get("status") != "fertig" else "der Empfänger ging nicht darauf ein.")
    if len(t["items"]) >= MAX_TURNS and not (t["kind"] == "frage" and last["agent"] != root["agent"]):
        return "du", "Nach %d Beiträgen nicht einig." % len(t["items"])
    return ("antwort" if t["kind"] == "frage" and len(t["items"]) > 1 and last["agent"] != root["agent"] else "offen"), ""


def _target(t, runs):
    """Lauf, in dessen Sitzung der letzte Beitrag geht, oder None (die Rolle hatte noch keinen)."""
    last = t["items"][-1]
    if len(t["items"]) > 1:                       # Antwort: an den, der davor sprach
        who = next((m["agent"] for m in reversed(t["items"][:-1]) if m["agent"] != last["agent"]), None)
        return next((h for h in relay.heads(runs) if h["agent"] == who), None)
    mine = [r for r in relay.heads([r for r in runs if (r.get("phase") or "develop") == t["to"]]) if r["agent"] != last["agent"]]
    return next((h for h in relay.heads(runs) if h["agent"] == mine[0]["agent"]), None) if mine else None


def has_room(kind, items, most=95.0):
    """Hat das Abo eines Agenten noch Kontingent? Ohne Angabe ja. items: letzter Stand (aiquota)."""
    it = next((x for x in items or [] if x.get("id") == kind), None)
    return not any((w.get("used_pct") or 0) >= most for w in (it or {}).get("windows") or [])


# -- Ablauf
def spent(runs):
    """Zustellungen seit dem letzten Schritt des Entwicklers: die Grenze gilt je Runde."""
    talk = [r for r in runs if aside(r)]
    dev = max([r["id"] for r in runs if (r.get("phase") or "develop") == "develop" and r not in talk] or [0])
    return sum(1 for r in talk if r["id"] > dev)


def next_step(runs, roles, busy=(), room=lambda agent: True, limit=MAX_DELIVER):
    """Was als Nächstes zu besprechen ist, vor jedem anderen Schritt des Ablaufs: None (nichts), {do: talk, run, ids, back} (zustellen),
    {do: stop, why, thread} (du entscheidest) oder {do: wait, why}. roles: Besetzung."""
    ts, wait = threads(runs), None
    for t in ts:
        if t["state"] == "du":
            return {"do": "stop", "why": "%s von %s an %s: %s Du entscheidest." % (KINDS[t["kind"]], relay.LABEL.get(t["from"]["role"], "?"), relay.LABEL.get(t["to"], "?"), t["why"]), "thread": t["id"], "who": "du"}
    due = [(t, _target(t, runs)) for t in ts if t["state"] in OPEN and t["kind"] != "hinweis"]
    for t, r in due:
        if r is None:
            has = bool((roles or {}).get(t["to"]))
            if has and ORDER.get(t["to"], 0) > max([ORDER.get(x.get("phase") or "develop", 0) for x in runs] or [0]):
                continue                           # kommt noch dran und bekommt die Nachricht beim Start
            return {"do": "stop", "why": "%s an %s, aber die Rolle %s. Du entscheidest." % (KINDS[t["kind"]], relay.LABEL.get(t["to"], "?"), "startet in dieser Aufgabe nicht mehr" if has else "ist nicht besetzt"), "thread": t["id"], "who": "du"}
        if r["agent"] in busy or r.get("status") in relay.BUSY:
            wait = wait or {"do": "wait", "why": "Eine Nachricht wartet, bis der Empfänger frei ist.", "who": "agent"}
            continue
        if spent(runs) >= limit:
            return {"do": "stop", "why": "Die Agenten haben in dieser Runde schon %d Nachrichten ausgetauscht. Lies mit und entscheide." % limit, "thread": t["id"], "who": "du"}
        if not room(r["agent"]):
            return {"do": "stop", "why": "Das Kontingent des Empfängers ist fast aufgebraucht. Zustellen oder selbst antworten?", "thread": t["id"], "who": "du"}
        same = [x for x, y in due if y is not None and y["id"] == r["id"]]
        return {"do": "talk", "run": r["id"], "ids": [x["id"] for x in same], "back": any(x["state"] == "antwort" for x in same), "from": t["items"][-1]["role"], "to": r.get("phase") or "develop",
                "why": "%s an %s zugestellt." % ("Antwort" if t["state"] == "antwort" else KINDS[t["kind"]] if len(same) == 1 else "%d Nachrichten" % len(same), relay.LABEL.get(r.get("phase") or "develop", "?"))}
    return wait


def steps(runs, head_of):
    """Läufe, die als Schritt des Ablaufs zählen. head_of(run) -> jüngster Commit. Reine Antworten fallen weg, ausser sie laufen noch oder
    ändern den Stand ihrer Rolle (_changed). Verglichen wird mit dem, was bis dahin galt, auch über mehrere Antworten hintereinander."""
    out, now = {}, {}                             # now: Lauf → was nach ihm gilt (bei einer Antwort ohne Änderung der Lauf davor)
    for r in sorted(runs, key=lambda r: r["id"]):
        prev = now.get(str(r.get("resume_of") or "")) or {}
        if only_talk(r.get("ask")) and r.get("status") not in relay.BUSY:
            if not _changed(r, prev, head_of):
                now[str(r["id"])] = prev
                continue
            if r.get("phase") == "test":          # der Tester meldet in einer Antwort nur, was sich ändert: der Rest gilt weiter
                new = _marks(r)
                r = dict(r, criteria=[c for c in r.get("criteria") or [] if c.get("state")] + [c for c in prev.get("criteria") or [] if c.get("n") not in new])
        now[str(r["id"])] = out[r["id"]] = r
    return [out[r["id"]] for r in runs if r["id"] in out]


def to_compare(runs):
    """Zwei Planer sind fertig und haben sich noch nicht abgeglichen: (Empfänger, anderer Plan) oder None. runs: run_view der Schritte."""
    runs = [r for r in runs if r.get("phase") != "coordinate"]
    if any((r.get("phase") or "develop") != "plan" for r in runs):
        return None
    last = {}
    for r in sorted(runs, key=lambda r: r["id"]):
        last[r.get("agent")] = r
    ps = sorted(last.values(), key=lambda r: r["id"])
    if len(ps) < 2 or any(r.get("status") != "fertig" or r.get("gate") or not r.get("summary") for r in ps) or any(str(r.get("ask") or "").startswith(HEAD_PLANS) for r in runs):
        return None
    return ps[-1], ps[0]


def compare_text(other, name):
    return HEAD_PLANS + ("%s hat zur selben Aufgabe diesen Plan gemacht:\n\n%s\n\nVergleiche ihn mit deinem. Übernimm, was besser ist, und schreib den gemeinsamen Plan vollständig in deinen Bericht. "
                         "Bleibt ein echter Streitpunkt, entscheide ihn nicht selbst: `tinyops-ask -d \"Frage\" \"Ansatz A: …\" \"Ansatz B: …\"` mit Vor- und Nachteil je Ansatz und deiner Empfehlung.") % (
        name, _quote(other.get("summary"), 5000))


# -- Texte
def _quote(t, n):
    t = str(t or "").strip()
    return "\n".join("> " + x for x in (t if len(t) <= n else t[:n] + " …").splitlines())


def compose(ts, name_of, back):
    """Auftragstext für eine Zustellung: jede Nachricht mit Nummer, dazu wie geantwortet wird."""
    out, size = [], 0
    for t in ts:
        m, root = t["items"][-1], t["items"][0]
        kind = "Antwort" if len(t["items"]) > 1 else KINDS[t["kind"]]
        s = "### Nr. %s · %s von %s (%s, Lauf %d)\n%s" % (m["id"], kind, name_of(m["agent"]), relay.LABEL.get(m["role"], m["role"]), m["run"], m["text"][:MAX_MSG])
        if len(t["items"]) > 1:
            s += "\n\nEs geht um: %s" % " ".join(root["text"].split())[:300]
        if size + len(s) > MAX_BODY:
            break
        out.append(s)
        size += len(s)
    note = all(t["kind"] == "hinweis" for t in ts[:len(out)])
    again = "Als Reviewer melde alle Befunde, die gelten, erneut mit `tinyops-finding`, als Tester alle Kriterien mit `tinyops-ak`: dieser Lauf ersetzt deinen letzten. "
    how = ("Das ist ein Hinweis, eine Antwort ist nicht nötig. Betrifft er deine Arbeit, passe sie an und schreib den Bericht neu; sonst sag kurz, dass sich nichts ändert." if note else
           "Mach damit weiter, wo du aufgehört hast, und schreib den Bericht neu. " + again + "Ist die Antwort unklar, frag mit `tinyops-say --antwort NR \"…\"` nach."
           if back else
           "Antworte auf jede Nummer, kurz und mit Fundstelle: `tinyops-say --antwort NR \"…\"`. Bei einem Einwand: `tinyops-say --einig NR \"…\"`, wenn er stimmt, sonst `--antwort` mit dem Grund. "
           "Mach sonst keine neue Arbeit. Als Entwickler änderst und committest du nur, was aus einem Einwand folgt, dem du zustimmst. Als Reviewer bleiben deine Befunde gültig; "
           "stimmst du einem Einwand zu, melde alle, die noch gelten, erneut mit `tinyops-finding`: was du nicht meldest, ist zurückgezogen. "
           "Als Planer schreib dann den ganzen angepassten Plan in den Bericht (`tinyops-report`). Als Tester melde ein Kriterium, das du jetzt anders beurteilst, mit `tinyops-ak`.")
    return (HEAD_BACK if back else HEAD_ONLY) + "\n\n".join(out) + "\n\n" + how, [t["id"] for t in ts[:len(out)]]


def parse(ask):
    """Zugestellte Nachrichten im Auftragstext eines Laufs, für die Anzeige: [{id, kind, name, role, run, text}] oder None."""
    a = str(ask or "")
    if not a.startswith((HEAD_ONLY, HEAD_BACK)):
        return None
    a = a.partition(PLAN_NEW)[0]
    hits = list(_SEC.finditer(a))
    out = []
    for h, nxt in zip(hits, hits[1:] + [None]):
        text = a[h.end():nxt.start() if nxt else len(a)].strip()
        if not nxt:
            text = text.rsplit("\n\n", 1)[0].strip()
        out.append({"id": h.group(1), "kind": h.group(2), "name": h.group(3), "role": relay.role_of(h.group(4)) or "", "run": int(h.group(5)), "text": text})
    return out


def _new_for(t, role, runs):
    """Diese Nachricht hat die Rolle noch nicht bekommen. An alle: jede Rolle bekommt sie einmal."""
    m, got = t["items"][0], {(r.get("phase") or "develop") for r in runs if r["id"] in t["items"][0]["sent"]}
    return t["from"]["role"] != role and len(t["items"]) == 1 and not m["closed"] and not m["du"] and (role not in got if t["to"] == "all" else t["to"] == role and not m["sent"])


def with_inbox(prompt, runs, role, limit=19500):
    """Auftrag mit den Nachrichten an die Rolle; passt es nicht, bleiben sie liegen und gelten nicht als zugestellt."""
    box = inbox(runs, role)
    return prompt + "\n\n" + box if box and prompt and len(prompt) + len(box) < limit else prompt


def inbox(runs, role):
    """Was eine Rolle beim nächsten Auftrag mitbekommt: Hinweise und wartende Fragen an sie, dazu was schon geklärt ist. '' wenn nichts."""
    new, done = [], []
    for t in threads(runs):
        m, last = t["items"][0], t["items"][-1]
        if _new_for(t, role, runs):
            new.append("- Nr. %s, %s vom %s: %s" % (m["id"], KINDS[t["kind"]], relay.LABEL.get(m["role"], m["role"]), " ".join(m["text"].split())[:600]))
        elif t["state"] in ("geklärt", "einig") and t["kind"] != "hinweis":
            a = m["du"]["text"] if m["du"] else last["text"]
            done.append("- %s → %s%s" % (" ".join(m["text"].split())[:220], "Entscheid: " if m["du"] else "", " ".join(str(a).split())[:300]))
    out = []
    if new:
        out.append("## Nachrichten der anderen Agenten\n\n%s\n\nFragen und Einwände beantwortest du mit `tinyops-say --antwort NR \"…\"` oder `--einig NR \"…\"`, während du arbeitest." % "\n".join(new[-6:]))
    if done:
        out.append("## Schon geklärt\n\nGilt als Vorgabe, nicht neu aufrollen:\n\n%s" % "\n".join(done[-5:]))
    return "\n\n".join(out)


# -- Speichern und Handeln. store: agent_run, agent_runs, agent_run_update
def _edit(store, mid, fn):
    rid, i = mid.split(".")
    r = store.agent_run(int(rid))
    says = relay.load((r or {}).get("says"))
    if not r or int(i) >= len(says):
        raise UserError("Diese Nachricht gibt es nicht (mehr).")
    fn(says[int(i)])
    store.agent_run_update(r["id"], says=relay.dump(says, r.get("says")))
    return r


def _sent(store, mid, rid):
    _edit(store, mid, lambda m: m.update(sent=(m.get("sent") or []) + [int(rid)]))


def mark(store, ticket, prompt, rid):
    """Nach einem Start: Nachrichten, die im Auftrag standen (inbox), gelten als zugestellt."""
    for t in threads(store.agent_runs(ticket=ticket)):
        m = t["items"][0]
        if rid not in m["sent"] and m["run"] != rid and ("- Nr. %s, " % m["id"]) in str(prompt or ""):
            _sent(store, m["id"], rid)


def adopt(store, ticket):
    """Der Empfänger hat geantwortet, aber nicht mit tinyops-say: sein Text gilt als Antwort, damit das Gespräch nicht hängen bleibt."""
    runs = {r["id"]: r for r in store.agent_runs(ticket=ticket)}
    for t in threads(list(runs.values())):
        last = t["items"][-1]
        r = runs.get(last["sent"][-1]) if t["state"] == "du" and last["sent"] else None
        text = str((r or {}).get("reply") or (r or {}).get("summary") or "").strip()
        if r and only_talk(r.get("ask")) and r.get("status") == "fertig" and text and r.get("agent") != last["agent"]:
            raw = store.agent_run(r["id"]).get("says")          # frisch: derselbe Lauf kann auf mehrere Fragen geantwortet haben
            says = relay.load(raw) + [{"to": last["role"], "text": text[:MAX_MSG], "ts": 0, "sent": [], "re": last["id"], "auto": True}]
            store.agent_run_update(r["id"], says=relay.dump(says, raw))


def deliver(store, ticket, step, send, name_of, audit):
    """Einen Schritt aus next_step zustellen; gibt den neuen Lauf zurück."""
    ts = {t["id"]: t for t in threads(store.agent_runs(ticket=ticket))}
    text, ids = compose([ts[i] for i in step["ids"] if i in ts], name_of, step["back"])
    if not ids:
        raise UserError("Nichts mehr zuzustellen.")
    for i in ids:                                 # der Planer hat zugestimmt: wer einwandte, arbeitet mit dem neuen Plan weiter
        m = ts[i]["items"][-1]
        plan = str((store.agent_run(m["run"]) or {}).get("summary") or "").strip() if m["end"] and m["role"] == "plan" else ""
        if plan and PLAN_NEW not in text:
            text += PLAN_NEW + "\n" + _quote(plan, 6000)
    new = send(step["run"], text)["id"]
    for i in ids:
        _sent(store, ts[i]["items"][-1]["id"], new)
    audit("agent.talk", ticket, do="deliver", kind=",".join(sorted({ts[i]["kind"] for i in ids})), run=step["run"], new_run=new, n=len(ids))
    return new


def act(store, body, send, name_of, audit, busy=()):
    """Deine Aktion an einem Gespräch: send (jetzt zustellen), decide (du entscheidest, geht an den Absender) oder close."""
    b = body or {}
    ticket, tid, do = str(b.get("ticket") or "").strip(), str(b.get("thread") or ""), b.get("do")
    runs = store.agent_runs(ticket=ticket) if ticket else []
    t = next((x for x in threads(runs) if x["id"] == tid), None) if ID.fullmatch(tid) else None
    if not t:
        raise UserError("Dieses Gespräch gibt es nicht (mehr).")
    if do == "close":
        _edit(store, tid, lambda m: m.update(closed=True))
        audit("agent.talk", ticket, do="close", kind=t["kind"], why=t["why"][:80])
        return {"ok": True}
    if do == "send":
        if t["to"] == "all" and len(t["items"]) == 1:
            picks, skipped = relay.targets(runs, "all", t["from"]["agent"])
            picks = [r for r in picks if r["agent"] not in busy and r["id"] not in t["items"][0]["sent"]]
            if not picks:
                raise UserError("Gerade ist niemand frei. " + "; ".join("%s %s" % (name_of(x["agent"]), x["why"]) for x in skipped))
            return {"run": [deliver(store, ticket, {"ids": [tid], "run": r["id"], "back": False}, send, name_of, audit) for r in picks][-1]}
        r = _target(t, runs)
        if not r:
            raise UserError("%s hatte an dieser Aufgabe noch keinen Lauf. Die Nachricht geht mit, sobald er startet." % relay.LABEL.get(t["to"], "Der Empfänger"))
        if r["agent"] in busy or r.get("status") in relay.BUSY:
            raise UserError("Der Empfänger arbeitet noch.")
        if t["state"] not in OPEN + ("wartet",):
            raise UserError("Schon zugestellt.")
        return {"run": deliver(store, ticket, {"ids": [tid], "run": r["id"], "back": t["state"] == "antwort"}, send, name_of, audit)}
    if do != "decide":
        raise UserError("Zustellen, entscheiden oder schliessen?")
    text = " ".join(str(b.get("text") or "").split())[:2000]
    if not text:
        raise UserError("Was gilt? Ein Satz reicht.")
    who = next((h for h in relay.heads(runs) if h["agent"] == t["from"]["agent"]), None)
    if not who or who["agent"] in busy or who.get("status") in relay.BUSY:
        raise UserError("Der Absender arbeitet noch. Danach noch einmal.")
    msg = HEAD_BACK + "### Nr. %s · Entscheid von %s (%s, Lauf %d)\n%s\n\nDas gilt. Mach damit weiter, wo du aufgehört hast, und schreib den Bericht neu." % (tid, "dem Menschen", "Mensch", who["id"], text)
    new = send(who["id"], msg)["id"]
    _edit(store, tid, lambda m: m.update(du={"text": text, "run": new}))
    audit("agent.talk", ticket, do="decide", kind=t["kind"], why=t["why"][:80], new_run=new)
    return {"run": new}


def view(runs, name_of):
    """Gespräche für die Oberfläche."""
    def one(m):
        return dict({k: m[k] for k in ("id", "run", "role", "text", "end", "sent")}, name=name_of(m["agent"]))
    return [{"id": t["id"], "kind": t["kind"], "label": KINDS[t["kind"]], "to": t["to"], "from": t["from"]["role"], "state": t["state"], "why": t["why"], "items": [one(m) for m in t["items"]],
             "du": (t["items"][0]["du"] or {}).get("text", ""), "can": (_target(t, runs) is not None or t["to"] == "all") and t["state"] in OPEN + ("wartet",)} for t in threads(runs)]


class Desk:
    """Anschluss des Ablaufs an die Gespräche; alles, was nach aussen geht, kommt als Funktion herein.
    store wie oben, roles_of(task) → Besetzung, busy_of() → arbeitende Agenten, room(agent) → hat Kontingent, send(run, text) → {id}."""

    def __init__(self, store, roles_of, busy_of, room, send, name_of, audit):
        self.store, self.roles_of, self.busy_of, self.room, self.send, self.name_of, self.audit = store, roles_of, busy_of, room, send, name_of, audit

    def _runs(self, task):
        return [r for r in self.store.agent_runs(ticket=task) if not r.get("mr")]

    def next(self, task):
        runs = self._runs(task)
        if any(r.get("status") in relay.BUSY for r in runs):
            return None                               # der Ablauf sagt selbst, dass jemand arbeitet
        s = next_step(runs, self.roles_of(task), self.busy_of(), self.room)
        pair = None if s else to_compare(runs)
        if pair:
            if spent(runs) < MAX_DELIVER and pair[0]["agent"] not in self.busy_of() and self.room(pair[0]["agent"]):
                return {"do": "talk", "compare": pair[1]["id"], "run": pair[0]["id"], "ids": [], "why": "Zwei Pläne: %s gleicht sie ab." % self.name_of(pair[0]["agent"]), "to": "plan", "from": "plan"}
        return s

    def do(self, task, step):
        if step.get("compare"):
            other = self.store.agent_run(step["compare"])
            new = self.send(step["run"], compare_text(other, self.name_of(other["agent"])))["id"]
            self.audit("agent.talk", task, do="compare", run=step["run"], new_run=new)
            return new
        return deliver(self.store, task, step, self.send, self.name_of, self.audit)
