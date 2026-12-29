"""Review eines Projekts, das in tinyops nicht eingerichtet ist (2026.53.4). Fachbereich Review, Regeln ohne App.

Nur «Nur die Änderungen» geht so: tinyops holt Diff und geänderte Dateien, ein Repository beim Agenten gibt es nicht. Was tinyops nicht kennt,
gilt als restricted (Entscheid vom 01.12.): nur lokale Agenten. Dein Haken gibt genau ein Review für Cloud-Agenten frei; er steht beim Lauf
und im Verlauf. Ist das Projekt eingerichtet, gilt immer dessen Datenklasse, nie der Haken."""
import json

WHY = ("Dieses Projekt ist in tinyops nicht eingerichtet und gilt als restricted: nur lokale Agenten. "
       "Für dieses eine Review kannst du Cloud-Agenten freigeben.")


def project(pid, name, released=False):
    """Ersatz für den fehlenden Eintrag, nur für diesen Lauf."""
    return {"id": pid, "name": name or "Projekt %s" % pid, "outside": True, "data_class": "internal" if released else "restricted", "cloud_paths": []}


def of_run(run, get, depth=50):
    """Das Projekt eines Laufs, wenn er so gestartet ist, sonst None. Eine Nachfrage in derselben Sitzung erbt es vom ersten Lauf."""
    seen = set()
    while run and run.get("id") not in seen and len(seen) < depth:
        seen.add(run.get("id"))
        try:
            mr = json.loads(run.get("mr") or "{}") or {}
        except ValueError:
            mr = {}
        o = mr.get("outside") if isinstance(mr, dict) else None
        if isinstance(o, dict):
            return project(run.get("project_id"), o.get("name"), o.get("released") is True)
        prev = str(run.get("resume_of") or "")
        run = get(int(prev)) if prev.isdigit() else None
    return None
