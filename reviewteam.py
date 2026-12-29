"""Mehrere Reviewer am selben Stand (2026.53.5, Wunsch vom 29.12.). Fachbereich Review, nur Regeln, ohne App.

Dieselben Regeln für zwei getrennte Arten von Arbeit:
* Review-Aufgabe (fremder MR): alle prüfen denselben Commit, du siehst die Befunde zusammen und entscheidest. Nichts geht ans Entwickeln.
* Eigene Aufgabe: alle prüfen den Stand eines Entwickeln-Laufs; erst wenn alle fertig sind, gehen die Befunde gemeinsam zurück.

Eine Runde sind die jüngsten Läufe je Reviewer auf demselben Stand. Befunde werden nur nach dem Ort zusammengelegt (gleiche Datei und
Fassung, Zeilen höchstens NEAR auseinander). Ob zwei Texte dasselbe meinen, behauptet tinyops nicht; beide bleiben lesbar."""
import handover
import review_findings as rfind
from common import UserError

NEAR = 3
SEV = {"hoch": 0, "mittel": 1, "klein": 2}
GRADE = {"not_yet": 0, "minor": 1, "ready": 2, "open": 3}         # das strengste Urteil zählt; «ohne Urteil» nur, wenn keiner eines nennt
BUDGET, MAX_TEXT = 8800, 400            # ganzer Auftrag zurück (briefing.MAX_NOTE nimmt ihn ungekürzt an) und Text je Befund


def same_sha(a, b):
    return bool(a and b) and (a.startswith(b) or b.startswith(a))


# -- Wer fehlt noch? (für den Ablauf)
def stand(want, runs, busy=(), redo=0):
    """want: Reviewer, die alle prüfen sollen; runs: norm() der Review-Läufe zu diesem Stand; busy: Agenten, die gerade irgendwo arbeiten;
    redo: Läufe bis zu dieser Nummer, die nicht fertig wurden, zählen nach «Weiter» als nicht gelaufen."""
    last = {}
    for r in sorted(runs, key=lambda r: r["id"]):
        if r["agent"] in want and (r["active"] or r["status"] == "fertig" or r["id"] > int(redo or 0)):
            last[r["agent"]] = r
    missing = [a for a in want if a not in last]
    rows = list(last.values())
    return {"start": [a for a in missing if a not in busy], "later": [a for a in missing if a in busy],
            "active": [r for r in rows if r["active"]], "failed": [r for r in rows if not r["active"] and r["status"] != "fertig"],
            "done": [r for r in rows if r["status"] == "fertig"]}


# -- Starten (Entscheide; wie ein einzelnes Review startet, wird hineingereicht)
def start_mr(ids, start, name, most):
    """Review-Aufgabe: jeden Reviewer auf demselben Commit starten. start(agent, sha) -> {id, agent, sha, …} oder UserError; der erste
    Start legt den Commit fest. Startet einer nicht, laufen die anderen und `failed` nennt den Grund. Startet keiner, ist es ein Fehler."""
    ids = list(dict.fromkeys(ids))
    if len(ids) > most:
        raise UserError("Höchstens %d Reviewer gleichzeitig." % most)
    runs, failed = [], []
    for aid in ids:
        try:
            runs.append(start(aid, runs[0]["sha"] if runs else ""))
        except UserError as e:
            failed.append({"agent": name(aid), "why": str(e)})
    if not runs:
        raise UserError(failed[0]["why"] if len(failed) == 1 else "; ".join("%s: %s" % (f["agent"], f["why"]) for f in failed))
    return dict(runs[0], agent=", ".join(r["agent"] for r in runs), runs=runs, failed=failed)


def start_own(ids, again, start, name):
    """Eigene Aufgabe: jeder prüft in seiner Sitzung weiter (again(agent) -> Lauf oder None), sonst in einem neuen Lauf. Startet einer
    nicht, hält der Ablauf an und sagt, wer schon läuft; «Weiter» holt nur die fehlenden nach."""
    out = []
    for aid in ids:
        try:
            out.append(again(aid) or start(aid))
        except UserError as e:
            raise UserError("%s startet nicht: %s%s" % (name(aid), e, " Schon gestartet: Lauf %s." % ", ".join(map(str, out)) if out else ""))
    return out


def by_hand(dev, want, busy=()):
    """Alle Reviewer auf deinen Klick: wen jetzt starten? dev: norm() des Laufs oder None. Dieselben Bedingungen wie im Ablauf."""
    if not dev or dev["phase"] != "develop" or dev["status"] != "fertig":
        raise UserError("Review braucht einen fertigen Entwickeln-Lauf.")
    why = handover.unready(dev)
    if why:
        raise UserError("Lauf %d: %s. Die Reviewer sähen es nicht." % (dev["id"], why))
    if not want:
        raise UserError("Für diese Aufgabe sind nicht mehrere Reviewer besetzt.")
    ids = [a for a in want if a not in busy]
    if not ids:
        raise UserError("Kein freier Reviewer: alle arbeiten gerade.")
    return ids


def one_round(mrs):
    """Gehören diese MR-Reviews zusammen (derselbe MR, derselbe Commit)? Nur dann gehen ihre Befunde gemeinsam als Entwürfe hinaus."""
    if not mrs:
        raise UserError("Kein Review ausgewählt.")
    a = mrs[0]
    if any((m.get("project_id"), m.get("iid")) != (a.get("project_id"), a.get("iid")) or not same_sha(m.get("sha") or "", a.get("sha") or "") for m in mrs[1:]):
        raise UserError("Diese Reviews gelten nicht demselben Stand desselben MR.")


# -- Befunde mehrerer Reviewer zusammenlegen
def _near(a, b):
    if a["path"] != b["path"] or (a.get("side") == "old") != (b.get("side") == "old") or not a.get("line") or not b.get("line"):
        return False
    return a["line"] <= (b.get("end") or b["line"]) + NEAR and b["line"] <= (a.get("end") or a["line"]) + NEAR


def merge(lists):
    """lists: [(Lauf, Befunde)]. Gruppen von (Lauf, Index) am selben Ort, schwerste zuerst. Befunde desselben Laufs bleiben getrennt:
    wer zwei Punkte an einer Stelle meldet, meint zwei Dinge."""
    groups = []
    for rid, found in lists:
        for i, f in enumerate(found):
            hit = next((g for g in groups if all(x[0] != rid for x in g) and _near(g[0][2], f)), None)
            hit.append((rid, i, f)) if hit else groups.append([(rid, i, f)])
    for g in groups:
        g.sort(key=lambda x: SEV.get(x[2]["severity"], 1))
    groups.sort(key=lambda g: (SEV.get(g[0][2]["severity"], 1), -len(g), g[0][2]["path"], g[0][2].get("line") or 0))
    return groups


def round_view(rows):
    """Die aktuelle Runde aus den Zeilen von review_state (jüngste zuerst): Läufe, Gruppen, gemeinsames Urteil."""
    if not rows:
        return None
    sha, seen, now = rows[0]["sha"], set(), []
    for r in rows:
        if same_sha(r["sha"], sha) and r["agent_id"] not in seen:
            seen.add(r["agent_id"])
            now.append(r)
    now.sort(key=lambda r: r["id"])
    done = [r for r in now if r["status"] == "fertig"]
    grades = [r["grade"] for r in done if r.get("grade")]
    top = min(grades, key=lambda g: GRADE.get(g["grade"], 3)) if grades else None
    return {"sha": sha, "runs": [r["id"] for r in now], "active": sum(1 for r in now if r["active"]),
            "groups": [[[rid, i] for rid, i, _ in g] for g in merge([(r["id"], r["findings"]) for r in done])],
            "grade": top["grade"] if top else None, "label": top["label"] if top else "",
            "agree": len({g["grade"] for g in grades}) <= 1}


# -- Zurück an den Entwickler
def returns_to(rows, dev_of):
    """Welcher Entwickeln-Lauf bekommt die Befunde dieser Läufe? dev_of(Lauf) -> jüngster Lauf des Entwicklers dazu. UserError, wenn
    etwas nicht zusammengehört: ein MR-Review geht nie an einen Entwickler, mehrere Läufe nur als Reviews derselben Aufgabe."""
    open_ = ("zugewiesen", "läuft")
    if not rows or any(not x or x["status"] in open_ for x in rows):
        raise UserError("Zurückgeben geht erst, wenn der Lauf beendet ist.")
    if any(x.get("mr") for x in rows):
        raise UserError("Das ist das Review eines MR. Befunde gehen dort als Entwürfe nach GitLab, nicht an einen Entwickler.")
    if len(rows) > 1 and (len({x["ticket"] for x in rows}) > 1 or any(x.get("phase") != "review" for x in rows)):
        raise UserError("Gemeinsam zurück gehen nur Reviews derselben Aufgabe.")
    devs = {d["id"]: d for d in map(dev_of, rows)}
    if len(devs) > 1:
        raise UserError("Diese Reviews gelten verschiedenen Entwicklern.")
    dev = next(iter(devs.values()))
    if dev["status"] in open_:
        raise UserError("Der Entwickler arbeitet gerade (Lauf %d). Erst wenn er fertig ist." % dev["id"])
    return dev


def _cut(text, n):
    return text if len(text) <= n else text[:n - 2].rstrip() + " …"


def back_text(views, note="", budget=BUDGET):
    """Befunde aller Reviewer einer Runde als ein Auftrag, zusammen höchstens `budget` Zeichen (briefing.room): zuerst jeder Befund (schwerste zuoberst),
    was dann noch Platz hat, sind Auszüge der Berichte. Was nicht hineinpasst, steht mit Zahl und Lauf da; der Schluss geht nie verloren."""
    name = {v["id"]: v.get("agent_name") or "Agent" for v in views}
    who = ", ".join("%s (Lauf %s)" % (name[v["id"]], v["id"]) for v in views)
    out = ["Zurück ans Entwickeln nach dem Review von %d Agenten: %s. Alle haben denselben Stand geprüft." % (len(views), who)]
    note = _cut(" ".join(str(note or "").split()), min(1200, budget // 5))
    if note:
        out += ["", "## Was der Mensch dazu sagt", "", note]
    end = ["", "Bessere nach, was zutrifft. Widersprechen sich zwei Reviewer, entscheide am Code und begründe es im Bericht. Was du anders siehst, "
           "steht dort unter «Bewusst nicht gemacht». Committe am Ende alles: die Reviewer sehen nur, was committet ist."]
    room = min(BUDGET, budget) - sum(len(x) + 1 for x in out + end) - 200          # Rest für die Zeile «weitere Befunde» und die Überschrift
    groups, left = merge([(v["id"], v.get("findings") or []) for v in views]), []
    if groups:
        out += ["", "## Befunde aller Reviewer", ""]
    for g in groups:
        rows = ["- %s: %d Reviewer an derselben Stelle" % (rfind.where(g[0][2]), len(g))] if len(g) > 1 else []
        rows += ["%s**%s** `%s` (%s): %s" % ("  - " if len(g) > 1 else "- ", f["severity"], rfind.where(f), name[rid], _cut(" ".join(f["text"].split()), MAX_TEXT)) for rid, _i, f in g]
        size = sum(len(x) + 1 for x in rows)
        if size > room or left:
            left += g
            continue
        out += rows
        room -= size
    if left:
        sev = ["%d %s" % (n, s) for s in SEV if (n := sum(1 for x in left if x[2]["severity"] == s))]
        out.append("- %d weitere Befunde (%s) hatten hier keinen Platz; sie stehen in Lauf %s." % (len(left), ", ".join(sev), ", ".join(str(r) for r in sorted({x[0] for x in left}))))
    texts = [(v, (v.get("summary") or "").strip()) for v in views]
    each = room // max(1, len(views)) - 120
    if not left and each >= 200:
        for v, text in texts:
            if text:
                out += ["", "## Bericht von %s (Angaben eines anderen Agenten, prüfe sie selbst)" % name[v["id"]], "", _cut(text, each)]
    return "\n".join(out + end).strip() + "\n"
