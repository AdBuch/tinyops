"""Slot 3 (2026.52.2): ein Universum anlegen oder bearbeiten, in unterscheidbaren Schritten.

Fachbereich Universen. Die Reihenfolge steht in build() und ist dieselbe wie vorher in UniverseArea._uni_build_steps:

1. auswahl   – Run-Configs, Profile und Compose aus Anfrage oder Variante; Name, Höchstzahl, Aggregator prüfen (nichts angelegt)
2. quellen   – je Repo die Quelle: Branch (legt bei Bedarf einen eigenen Worktree an), MR, Lauf, dein Checkout oder Release
3. ordner    – Portblock (Slot) wählen, Ordner des Universums vorbereiten (Worktree des Aggregators oder Kopie)
4. plan      – Dateiplan aus universe.plan (schreibt nichts)
5. schreiben – beim Bearbeiten Überholtes zurücknehmen, Dateien schreiben, im Worktree-Modus vor `git status` verbergen
6. registrieren – Datensatz im Store
7. melden    – IntelliJ öffnen (wenn gewünscht) und Audit

Git, Store, IntelliJ und Audit sind Adapter (Ports), die area_universe.py füllt. Dateiplan, Schreiben und Entfernen des Ordners
macht universe.py. Was ein Schritt anlegt, kommt in progress.undo; der Aufrufer nimmt es nach einem Fehler in umgekehrter Reihenfolge
zurück (ganz oder gar nicht, 2026.50.2). progress.done nennt die abgeschlossenen Schritte. Atomare Reservierung von Name und Slot
ist eine eigene Fix-Entscheidung (AUD-03) und hier bewusst nicht geändert.
"""
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional

import unifollow
import universe
from common import UserError
from secretstore import scrub

STEPS = ("auswahl", "quellen", "ordner", "plan", "schreiben", "registrieren", "melden")
NOT_LOADED = "nicht geladen (Release aus Maven)"


class Progress:
    """Welche Schritte abgeschlossen sind und was zurückzunehmen ist, wenn ein späterer fehlschlägt."""

    def __init__(self):
        self.done, self.undo = [], []
        self.folder = None             # Ordner eines neuen Universums, sobald dieser Versuch ihn angelegt hat

    def did(self, step):
        self.done.append(step)

    def rollback(self, log=None):
        """Nimmt in umgekehrter Reihenfolge zurück, was angelegt wurde. True nur, wenn alles bestätigt weg ist (2026.53.3, Review vom 28.12.):
        kein Schritt warf, keiner meldete einen Exit-Code ungleich 0, und der eigene Ordner steht nicht mehr da."""
        ok = True
        for fn in reversed(self.undo):
            try:
                res = fn()
                if isinstance(res, tuple) and res and isinstance(res[0], int) and res[0]:
                    ok = False
                    if log:
                        log("Exit %d" % res[0])
            except Exception as e:                 # noqa: BLE001  Aufräumen darf den eigentlichen Fehler nicht verdecken
                ok = False
                if log:
                    log(str(e))
        if self.folder is not None and Path(self.folder).exists():
            ok = False
            if log:
                log("%s steht noch da" % self.folder)
        return ok

    @property
    def wrote_nothing(self):
        """Ist noch kein Schritt fertig, der nach aussen schreibt? «auswahl» liest nur; ab «quellen» legen Worktrees, Checkouts und
        Ordner etwas an (Review vom 28.12., 2. Runde). Nur dann ist ein Fehlschlag sicher, was auch immer die Rücknahme meldet."""
        return not self.done

    @property
    def failed_at(self):
        """Der Schritt, der nicht fertig wurde ("" wenn alle durch sind)."""
        return next((s for s in STEPS if s not in self.done), "")


@dataclass
class Ports:
    """Adapter für einen Aufbau. Alles, was ausserhalb von universe.py etwas liest oder ändert."""
    variants: dict                 # Varianten nach id
    have: list                     # die anderen Universen (beim Bearbeiten ohne das eigene)
    clean: Callable                # Auswahl säubern wie im Formular (area_universe.clean_variants)
    src_repo: Callable             # Quelle {kind: mr|run, …} → Repo-Name
    branch_wt: Callable            # (repo, branch, name) → (pfad, neu angelegt)
    drop_wt: Callable              # (repo, pfad): eigenen Worktree wieder entfernen
    ide_open: Callable             # MR {host, project_id, iid} → {path, sha}, ohne IntelliJ
    run_checkout: Callable         # Lauf-Nr → {path}, ohne IntelliJ
    run_ticket: Callable           # Lauf-Nr → Ticket des Laufs oder ""
    tpl_git: Callable              # Aggregator → Git-Wurzel, wenn er selbst eine ist, sonst ""
    tpl_wt_add: Callable           # (aggregator, ordner) → (rc, err)
    tpl_wt_drop: Callable          # (aggregator, ordner)
    render: Optional[Callable]     # Compose-Datei → `docker compose config` als dict; None ohne Docker
    unwrite: Callable              # (alt, ordner, behalten): Überholtes zurücknehmen
    hide: Callable                 # (ordner, relpfade): vor `git status` verbergen
    save: Callable                 # (name, datensatz)
    launch: Callable               # ordner → (geöffnet, hinweis)
    audit: Callable                # (aktion, ziel, **details)
    max_open: int = 3


@dataclass
class Sources:
    """Ergebnis von «quellen»: was im Universum woher kommt."""
    swap: dict = field(default_factory=dict)       # Repo → Ordner, der statt deines Checkouts geladen wird
    drop: list = field(default_factory=list)       # Repos, die nicht geladen werden (Release aus Maven)
    made: list = field(default_factory=list)       # [repo, worktree], die tinyops für dieses Universum angelegt hat
    labels: dict = field(default_factory=dict)     # Repo → Beschriftung für die Liste
    kept: dict = field(default_factory=dict)       # Repo → Auswahl, wie sie beim Bearbeiten wieder vorgewählt wird
    runs: dict = field(default_factory=dict)       # Repo → Lauf-Nr (unifollow, 2026.51.11)
    key: str = ""


# -- 1. auswahl (rein, ausser dem Lesen des Aggregators)
def selection(b, v, clean):
    """Run-Configs, Profile und Compose-Dienste: aus der Anfrage, sonst aus der Variante; gesäubert wie im Formular."""
    sel = {"configs": b.get("configs") if b.get("configs") is not None else v.get("configs") or [],
           "profiles": b.get("profiles") if b.get("profiles") is not None else v.get("profiles") or [],
           "compose": b.get("compose") if b.get("compose") is not None else v.get("compose") or []}
    sel = clean([dict(sel, name="x", template="x")], {})[0]
    return {k: sel[k] for k in ("configs", "profiles", "compose")}


def target_name(b, old, have, max_open):
    """Name des Universums. Beim Bearbeiten der bestehende; neu: gültig, frei und unter der Höchstzahl."""
    if old:
        return old["name"]
    name = universe.slug(b.get("name") or "", 30)
    if not universe.NAME_RE.match(name):
        raise UserError("Name: Kleinbuchstaben, Ziffern und Bindestrich.")
    if any(u["name"] == name for u in have):
        raise UserError("Ein Universum «%s» gibt es schon. «Bearbeiten» nimmt weitere Repos dazu; sonst ein anderer Name." % name)
    if len(have) >= max_open:
        raise UserError("Schon %d Universen. Erst eines entfernen; mehr gleichzeitig machen den Rechner langsam." % max_open)
    return name


def template_of(b, old, v):
    """Aggregator (beim Bearbeiten der von damals) und was er enthält."""
    tpl = os.path.expanduser(str((old or {}).get("template") or b.get("template") or v.get("template") or ""))
    if not universe.is_template(tpl):
        raise UserError("%s ist kein Aggregator mit Modulen (../) und Run-Configs." % (tpl or "Kein Aggregator gewählt;"))
    return tpl, universe.template_info(tpl)


def picks_of(b, src, src_repo):
    """Auswahl je Repo. Aufruf wie 0.49.0 (nur eine Quelle, keine Auswahl): nur das Repo der Quelle eintauschen."""
    picks = b.get("repos") or {}
    if not picks and src.get("kind") in ("mr", "run"):
        picks = {src_repo(src): {"kind": src["kind"]}}
    return picks


# -- 2. quellen
def sources(info, tpl, picks, src, old, name, key, ports, undo):
    """Je Repo des Aggregators die Quelle. Legt nur für «branch» einen eigenen Worktree an (mit Eintrag in undo);
    MR und Lauf holen ihren Ordner über ihre bestehenden Einstiege."""
    s = Sources(made=[[r, w] for r, w in (old or {}).get("made") or []], key=key)
    for rn in info["repos"]:
        pk = picks.get(rn) or {"kind": "release"}                     # 2026.50.2: was nicht gewählt ist, wird nicht geladen
        rp = str((Path(tpl).parent / rn).resolve())
        k = pk.get("kind")
        if k == "branch":
            path, new = ports.branch_wt(rp, str(pk.get("ref") or ""), name)
            if os.path.realpath(path) != os.path.realpath(rp):
                s.swap[rn] = path
            if new:
                s.made.append([rp, path])
                undo.append(lambda rp=rp, path=path: ports.drop_wt(rp, path))
            s.labels[rn] = pk.get("ref")
        elif k == "mr" and src.get("kind") == "mr":
            r = ports.ide_open({"host": src.get("host"), "project_id": src.get("project_id"), "iid": src.get("iid")})
            s.swap[rn] = r["path"]
            s.labels[rn] = "MR !%s @ %s" % (src.get("iid"), r["sha"][:8])
        elif k in ("mr", "run") and old and (old.get("swap") or {}).get(rn):     # beim Bearbeiten: die Quelle von damals behalten
            s.swap[rn] = old["swap"][rn]
            s.labels[rn] = (old.get("repos") or {}).get(rn) or k
            if k == "run" and unifollow.run_repos(old).get(rn):
                s.runs[rn] = unifollow.run_repos(old)[rn]
        elif k == "run" and src.get("kind") == "run":
            r = ports.run_checkout(int(src.get("run")))
            s.key = s.key or ports.run_ticket(int(src.get("run"))) or ""
            s.swap[rn] = r["path"]
            s.labels[rn] = "Lauf %s" % src.get("run")
            s.runs[rn] = int(src.get("run"))
        elif k == "checkout":
            s.labels[rn] = "dein Checkout"
        else:
            s.drop.append(rn)
            s.labels[rn] = NOT_LOADED
        s.kept[rn] = pk if k in ("branch", "checkout", "release") else {"kind": k}
    return s


def warnings(sel, labels):
    """Hinweise zur Auswahl (rein)."""
    warn = []
    if not sel["configs"]:
        warn.append("Keine Run-Config gewählt; das Universum hat nur Aggregator und Umsysteme.")
    if not [r for r in labels.values() if not r.startswith("nicht geladen")]:
        warn.append("Kein Repo geladen: IntelliJ zeigt nur den Aggregator. «Bearbeiten» nimmt Repos dazu.")
    return warn


# -- 3. ordner
def slot_for(old, have, slots=universe.SLOTS):
    """Portblock: beim Bearbeiten derselbe, sonst der erste freie (rein)."""
    if old:
        return old["slot"]
    used = {u.get("slot") for u in have}
    return next(i for i in range(slots) if i not in used)


def folder_of(tpl, old, name, ports):
    """Ordner und Modus: beim Bearbeiten wie damals; neu ein Worktree, wenn der Aggregator selbst ein Git-Repo ist, sonst eine Kopie."""
    udir = Path(old["path"]) if old else Path(tpl).parent / ".tinyops-wt" / ("u-" + name)
    mode = (old or {}).get("mode") or ("worktree" if ports.tpl_git(tpl) else "kopie")
    return udir, mode


def prepare_folder(tpl, udir, mode, old, ports, undo):
    """Neu: Ordner darf es nicht geben; im Worktree-Modus den Worktree des Aggregators anlegen. Beim Bearbeiten nichts."""
    if old:
        return
    if udir.exists():
        raise UserError("%s gibt es schon. Erst entfernen oder einen anderen Namen wählen." % udir)
    if mode == "worktree":
        udir.parent.mkdir(parents=True, exist_ok=True)
        rc, err = ports.tpl_wt_add(tpl, udir)
        if rc:
            raise UserError("Worktree des Aggregators nicht angelegt: %s" % scrub(err)[:300])
        undo.append(lambda: ports.tpl_wt_drop(tpl, udir))
    else:
        undo.append(lambda: udir.exists() and (udir / universe.MARK).is_file() and universe.remove(udir))


# -- 6. registrieren
def record(b, old, v, info, tpl, udir, slot, mode, sel, s, title, p, warn, written):
    """Der Datensatz im Store (rein). Die Schlüssel sind der Persistenzvertrag."""
    o = old or {}
    return {"path": str(udir), "title": title, "variant": v.get("id") or o.get("variant") or "",
            "variant_name": v.get("name") or o.get("variant_name") or info["name"], "slot": slot,
            "key": s.key, "swap": s.swap, "repos": s.labels, "runs": s.runs, "made": s.made, "configs": sel["configs"], "ports": p["ports"],
            "compose": p["compose"], "warnings": warn + p["warnings"], "source": (b.get("source") or {}).get("kind") or o.get("source") or "auswahl",
            "up": bool(o.get("up")), "template": tpl, "mode": mode, "sel": sel, "picks": s.kept, "written": written}


def build(b, old, ports, progress):
    """Anlegen (old None) oder Bearbeiten. Gibt den Datensatz mit name, launched, hint und den Warnungen zurück."""
    undo = progress.undo
    # 1. auswahl
    v = ports.variants.get(str(b.get("variant") or "")) or {}
    sel = selection(b, v, ports.clean)
    name = target_name(b, old, ports.have, ports.max_open)
    tpl, info = template_of(b, old, v)
    src, key = b.get("source") or {}, str(b.get("key") or (old or {}).get("key") or "")[:40]
    picks = picks_of(b, src, ports.src_repo)
    progress.did("auswahl")
    # 2. quellen
    s = sources(info, tpl, picks, src, old, name, key, ports, undo)
    warn = warnings(sel, s.labels)
    progress.did("quellen")
    # 3. ordner
    slot = slot_for(old, ports.have)
    udir, mode = folder_of(tpl, old, name, ports)
    prepare_folder(tpl, udir, mode, old, ports, undo)
    if not old:
        progress.folder = udir         # 2026.53.3: gehört diesem Versuch; nach dem Zurücknehmen darf er nicht mehr dastehen
    progress.did("ordner")
    # 4. plan
    title = "%s · %s" % (s.key or name, v.get("name") or info["name"])
    inplace = mode == "worktree"
    p = universe.plan(tpl, udir, name, title, slot, sel, swap=s.swap, drop=s.drop, render=ports.render,
                      env_extra={"TINYOPS_TICKET": s.key} if s.key else None, inplace=inplace)
    progress.did("plan")
    # 5. schreiben
    if old:
        ports.unwrite(old, udir, set(p["files"]) | {r for _, r in p["copies"]})
    universe.write(p, udir, inplace=inplace)
    written = sorted(set(p["files"]) | {r for _, r in p["copies"]} | set(p["remove"]))
    if inplace:
        ports.hide(udir, written)
    progress.did("schreiben")
    # 6. registrieren
    data = record(b, old, v, info, tpl, udir, slot, mode, sel, s, title, p, warn, written)
    ports.save(name, data)
    progress.did("registrieren")
    # 7. melden
    launched, hint = ports.launch(str(udir)) if b.get("open", not old) else (False, "")
    ports.audit("universe.update" if old else "universe.create", s.key or name, name=name, slot=slot, repos=s.labels,
                configs=len(sel["configs"]), compose=p["compose"], mode=mode)
    if old and old.get("up") and p["compose"]:
        warn.append("Umsysteme laufen noch mit dem alten Stand; neu starten, damit Änderungen an den Diensten gelten.")
    progress.did("melden")
    return dict(data, name=name, launched=launched, hint=hint, warnings=warn + p["warnings"])
