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


def key(run_id):
    return "outside.run.%d" % int(run_id)


def dump(p):
    """Was beim Lauf steht: Projekt, Name und ob du es freigegeben hast. Jeder Lauf hat seine eigene Angabe, nichts wird über frühere Läufe gesucht."""
    return json.dumps({"id": p["id"], "name": p["name"], "released": p["data_class"] == "internal"}, ensure_ascii=False)


def of_run(run, kv_get):
    """Das Projekt eines Laufs, der ohne eingerichtetes Projekt zugewiesen wurde, sonst None."""
    try:
        d = json.loads(kv_get(key(run["id"])) or "null")
    except ValueError:
        return None
    if not isinstance(d, dict) or d.get("id") != run.get("project_id"):
        return None
    return project(d["id"], d.get("name"), d.get("released") is True)


def of_session(run, kv_get):
    """Für eine Nachfrage in derselben Sitzung: nur, wenn der Lauf nur die Änderungen kannte (mode api). Eine neue Sitzung oder ein Lauf mit
    Repository erbt nie etwas (Review vom 29.12.)."""
    return of_run(run, kv_get) if run.get("mode") == "api" else None
