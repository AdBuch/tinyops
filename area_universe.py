"""Universen (0.49): ein Ticket-Stand mit seinen Anwendungen und Umsystemen, in IntelliJ unter einem Namen.

Bereich von App. Die Dateien baut universe.py (rein); hier: Varianten aus den Einstellungen, Worktree holen (wie «In IntelliJ
öffnen»), anlegen, Umsysteme hoch und runter (nur auf Klick, `docker compose -p tinyops-<name>`), IntelliJ öffnen, entfernen.
Alles nur am Rechner selbst (routes.py lässt gekoppelte Geräte bei /api/universes/ nicht schreiben). Nichts wird gepusht,
kein Image gebaut oder hochgeladen; Compose baut lokal, wenn eine Datei das so will.
"""
import json
import os
import shutil
import subprocess
import threading
import time
from pathlib import Path

import tlog
import universe
import workspaces
from common import UserError
from secretstore import scrub

log = tlog.get("app")
MAX_OPEN = 3


def clean_variants(raw, errors):
    """Varianten aus dem Formular: {id, name, template, configs, profiles, compose: [{file, services}], drop}."""
    out, seen = [], set()
    for i, v in enumerate((raw or [])[:20]):
        if not isinstance(v, dict):
            continue
        name = str(v.get("name") or "").strip()[:80]
        tpl = os.path.expanduser(str(v.get("template") or "").strip())
        if not name or not tpl:
            errors["universes.%d" % i] = "Name und Vorbild (Aggregator-Ordner) gehören dazu."
            continue
        vid = universe.slug(v.get("id") or name, 30)
        while vid in seen:
            vid += "-2"
        seen.add(vid)
        lst = lambda k, n=60: [str(x).strip()[:120] for x in (v.get(k) or []) if str(x).strip()][:n]   # noqa: E731
        comp = [{"file": str(c.get("file") or "")[:400], "services": [str(s)[:80] for s in (c.get("services") or [])][:30]}
                for c in (v.get("compose") or [])[:10] if isinstance(c, dict) and c.get("file") and c.get("services")]
        out.append({"id": vid, "name": name, "template": tpl, "configs": lst("configs"), "profiles": lst("profiles", 10),
                    "compose": comp, "drop": lst("drop", 20), "note": str(v.get("note") or "")[:300]})
    return out


class UniverseArea:
    USES = {"area_ide": ("ide_open", "run_checkout", "_launch_ide")}

    def _uni_cfg(self):
        return self.cfg.get("universes") or {}

    def _uni_jobs(self):
        if not hasattr(self, "_ujobs"):
            self._ujobs = {}
        return self._ujobs

    # -- lesen
    def universes(self, full=True):
        """Angelegte Universen mit Zustand der Umsysteme, die Varianten und (mit full) gefundene Vorbilder."""
        if self.demo:
            return _demo()
        jobs = self._uni_jobs()
        items = []
        for u in self.store.uni_all():
            p = Path(u.get("path") or "")
            j = jobs.get(u["name"]) or {}
            items.append(dict(u, exists=(p / universe.MARK).is_file(), job=j.get("state") or "", log=j.get("log") or "",
                              up=u.get("up") and j.get("state") != "stoppt"))
        roots = [x["path"] for x in workspaces.roots_of(self.cfg)]
        return {"items": items, "variants": self._uni_cfg().get("variants") or [], "max": MAX_OPEN,
                "templates": universe.find_templates(roots) if full else [], "roots": roots, "docker": bool(shutil.which("docker"))}

    def universe_template(self, path):
        """Run-Configs, Repos und Compose-Dienste eines Vorbilds, für den Varianten-Editor."""
        if self.demo:
            return _demo_template()
        p = os.path.expanduser(str(path or ""))
        if not universe.is_template(p):
            raise UserError("%s ist kein Aggregator mit Modulen (../) und Run-Configs." % (p or "(leer)"))
        return universe.template_info(p)

    # -- Varianten speichern (Einstellungen, nur am Rechner)
    def universe_variants(self, b):
        if self.demo:
            raise UserError("Im Demo-Modus werden keine Einstellungen gespeichert.")
        errors = {}
        vs = clean_variants(b.get("variants"), errors)
        if errors:
            err = UserError("Einige Angaben sind ungültig: " + "; ".join(errors.values()))
            err.data = {"errors": errors}
            raise err
        import settings
        disk = {}
        if self.config_path.exists():
            with open(self.config_path, encoding="utf-8") as f:
                disk = json.load(f)
        disk["universes"] = dict(disk.get("universes") or {}, variants=vs)
        settings.write_config(self.config_path, disk)
        self.audit("universe.variants", "", count=len(vs))
        self.reload()
        return {"saved": True, "variants": vs}

    # -- anlegen
    def _uni_render(self, file):
        """`docker compose config` für eine Datei, im Ordner der Datei (dort liegt ihre .env)."""
        try:
            r = subprocess.run(["docker", "compose", "-f", file, "config", "--format", "json"], cwd=str(Path(file).parent), capture_output=True,
                               text=True, timeout=60, stdin=subprocess.DEVNULL)
        except (OSError, subprocess.TimeoutExpired) as e:
            raise UserError("docker compose config für %s: %s" % (Path(file).name, e))
        if r.returncode:
            raise UserError("docker compose config für %s: %s" % (Path(file).name, scrub(r.stderr.strip())[:300]))
        return json.loads(r.stdout or "{}")

    def universe_create(self, b):
        """Aus einer Variante und einem Stand (MR, Lauf oder deine Checkouts) ein Universum anlegen. Öffnet IntelliJ, wenn gewünscht."""
        vs = {v["id"]: v for v in self._uni_cfg().get("variants") or []}
        v = vs.get(str(b.get("variant") or ""))
        if self.demo:
            return {"name": universe.slug(b.get("name") or "demo"), "path": "/home/demo/work/.tinyops-wt/u-demo", "launched": False,
                    "hint": "Demo: nichts angelegt.", "ports": [], "warnings": []}
        if not v:
            raise UserError("Diese Variante gibt es nicht (mehr). Einstellungen → Universen.")
        have = self.store.uni_all()
        name = universe.slug(b.get("name") or "", 30)
        if not universe.NAME_RE.match(name):
            raise UserError("Name: Kleinbuchstaben, Ziffern und Bindestrich.")
        if any(u["name"] == name for u in have):
            raise UserError("Ein Universum «%s» gibt es schon. Anderer Name, oder das alte zuerst entfernen." % name)
        if len(have) >= MAX_OPEN:
            raise UserError("Schon %d Universen. Erst eines entfernen; mehr gleichzeitig machen den Rechner langsam." % MAX_OPEN)
        tpl = v["template"]
        if not universe.is_template(tpl):
            raise UserError("Das Vorbild %s ist kein Aggregator mit Run-Configs (mehr)." % tpl)
        swap, src, key = {}, b.get("source") or {}, str(b.get("key") or "")
        kind = src.get("kind") or "checkout"
        if kind == "mr":
            r = self.ide_open({"host": src.get("host"), "project_id": src.get("project_id"), "iid": src.get("iid")}, launch=False)
            swap[self._uni_repo_of(r["path"])] = r["path"]
        elif kind == "run":
            r = self.run_checkout(int(src.get("run")), launch=False)
            key = key or (self.store.agent_run(int(src.get("run"))) or {}).get("ticket") or ""
            swap[self._uni_repo_of(r["path"])] = r["path"]
        info = universe.template_info(tpl)
        warn = []
        for rn in list(swap):
            if rn not in info["repos"]:
                warn.append("Das Repo %s gehört nicht zum Vorbild %s; das Universum nimmt deine Checkouts." % (rn, info["name"]))
                swap.pop(rn)
        used = {u.get("slot") for u in have}
        slot = next(i for i in range(universe.SLOTS) if i not in used)
        udir = Path(tpl).parent / ".tinyops-wt" / ("u-" + name)
        title = "%s · %s" % (name, v["name"])
        render = self._uni_render if shutil.which("docker") else None
        p = universe.plan(tpl, udir, name, title, slot, v, swap=swap, drop=v.get("drop") or (), render=render,
                          env_extra={"TINYOPS_TICKET": key} if key else None)
        universe.write(p, udir)
        data = {"path": str(udir), "title": title, "variant": v["id"], "variant_name": v["name"], "slot": slot, "key": key, "swap": swap,
                "ports": p["ports"], "compose": p["compose"], "warnings": warn + p["warnings"], "source": kind, "up": False}
        self.store.uni_set(name, data)
        launched, hint = self._launch_ide(str(udir)) if b.get("open", True) else (False, "")
        self.audit("universe.create", key or name, name=name, variant=v["id"], slot=slot, source=kind, compose=p["compose"])
        return dict(data, name=name, launched=launched, hint=hint)

    def _uni_repo_of(self, wt):
        """Repo-Name eines Worktrees von tinyops: `<repo>-mr12-…` oder `<repo>-run7`."""
        n = Path(wt).name
        for sep in ("-mr", "-pr", "-run"):
            if sep in n:
                return n.rsplit(sep, 1)[0]
        return n

    # -- Umsysteme, IntelliJ, entfernen
    def _uni_get(self, name):
        u = next((x for x in self.store.uni_all() if x["name"] == str(name or "")), None)
        if not u:
            raise UserError("Dieses Universum kennt tinyops nicht (mehr).")
        return u

    def universe_action(self, action, b):
        if self.demo:
            return {"ok": True, "message": "Demo: nichts ausgeführt."}
        u = self._uni_get(b.get("name"))
        if action == "open":
            launched, hint = self._launch_ide(u["path"])
            self.audit("universe.open", u.get("key") or u["name"], name=u["name"], launched=launched)
            return {"launched": launched, "hint": hint, "path": u["path"]}
        if action in ("up", "down"):
            if not u.get("compose"):
                raise UserError("Dieses Universum hat keine Umsysteme (keine Compose-Dienste in der Variante).")
            return self._uni_compose(u, action)
        if action == "remove":
            return self._uni_remove(u, bool(b.get("force")))
        raise UserError("Unbekannte Aktion.")

    def _uni_compose(self, u, action):
        jobs = self._uni_jobs()
        if (jobs.get(u["name"]) or {}).get("state") in ("startet", "stoppt"):
            raise UserError("Läuft schon. Kurz warten.")
        argv = ["docker", "compose", "-p", universe.project(u["name"]), "-f", str(Path(u["path"]) / "compose.yaml")]
        argv += ["up", "-d", "--wait"] if action == "up" else ["down", "-v"]
        st = {"state": "startet" if action == "up" else "stoppt", "log": "", "ts": time.time()}
        jobs[u["name"]] = st

        def work():
            try:
                r = subprocess.run(argv, cwd=u["path"], capture_output=True, text=True, timeout=900, stdin=subprocess.DEVNULL)
                st["log"] = scrub((r.stdout + r.stderr)[-4000:])
                ok = r.returncode == 0
            except (OSError, subprocess.TimeoutExpired) as e:
                st["log"], ok = scrub(str(e)), False
            st["state"] = ("läuft" if action == "up" else "gestoppt") if ok else "fehler"
            d = {k: v for k, v in u.items() if k not in ("name", "created")}
            d["up"] = ok and action == "up"
            self.store.uni_set(u["name"], d)
            self.audit("universe." + action, u.get("key") or u["name"], ok=ok, name=u["name"])
            if hasattr(self, "hub"):
                self.hub.publish("universe")
        threading.Thread(target=work, name="universe-" + action, daemon=True).start()
        return {"ok": True, "state": st["state"]}

    def _uni_remove(self, u, force):
        """Umsysteme mit ihren Volumes herunterfahren, Ordner löschen (nur mit Markierung, nur unter .tinyops-wt).
        Den Worktree des Tickets räumt «Worktrees» auf, wie bisher; er bleibt hier stehen."""
        p = Path(u["path"])
        if u.get("compose") and shutil.which("docker") and (p / "compose.yaml").is_file():
            try:
                r = subprocess.run(["docker", "compose", "-p", universe.project(u["name"]), "-f", str(p / "compose.yaml"), "down", "-v"],
                                   cwd=str(p), capture_output=True, text=True, timeout=300, stdin=subprocess.DEVNULL)
                if r.returncode and not force:
                    err = UserError("Umsysteme liessen sich nicht stoppen: %s. Trotzdem entfernen?" % scrub(r.stderr.strip())[:200])
                    err.data = {"force": True}
                    raise err
            except (OSError, subprocess.TimeoutExpired) as e:
                if not force:
                    raise UserError("docker compose down: %s" % e)
        if p.exists():
            try:
                universe.remove(p)
            except ValueError as e:
                raise UserError(str(e))
        self.store.uni_delete(u["name"])
        self._uni_jobs().pop(u["name"], None)
        self.audit("universe.remove", u.get("key") or u["name"], name=u["name"])
        return {"ok": True}


def _demo():
    v = [{"id": "app-h2", "name": "Backend und Frontend (H2)", "template": "/home/demo/work/dlp-universe",
          "configs": ["Backend", "Frontend"], "profiles": ["h2"], "compose": [], "drop": [], "note": ""},
         {"id": "mailhandler", "name": "Mailhandler mit Postgres, Redis, ActiveMQ", "template": "/home/demo/work/dlp-mailhandler-universe",
          "configs": ["Mailhandler", "Mail-Server", "Scanner-Mock"], "profiles": [], "compose": [{"file": "/home/demo/work/dlp-mailhandler/docker-compose.yml", "services": ["postgres", "redis", "activemq"]}],
          "drop": [], "note": ""}]
    items = [{"name": "dlp-512", "title": "dlp-512 · Mailhandler mit Postgres, Redis, ActiveMQ", "path": "/home/demo/work/.tinyops-wt/u-dlp-512",
              "variant": "mailhandler", "variant_name": v[1]["name"], "slot": 0, "key": "DLP-512", "source": "mr", "compose": True, "up": True,
              "exists": True, "job": "läuft", "log": "", "created": time.time() - 3600, "warnings": [],
              "swap": {"dlp-mailhandler": "/home/demo/work/.tinyops-wt/dlp-mailhandler-mr41-1a2b3c4d"},
              "ports": [{"name": "postgres:5432", "port": 21000, "orig": 5432}, {"name": "redis:6379", "port": 21001, "orig": 6379},
                        {"name": "activemq:61616", "port": 21002, "orig": 61616}, {"name": "Mailhandler", "port": 21003, "orig": 8088}]}]
    return {"items": items, "variants": v, "max": MAX_OPEN, "templates": [x["template"] for x in v], "roots": ["/home/demo/work"], "docker": True}


def _demo_template():
    return {"path": "/home/demo/work/dlp-universe", "name": "dlp-universe", "modules": ["../dlp-core", "../dlp-web"], "repos": ["dlp-core", "dlp-web"],
            "configs": [{"name": "Backend", "kind": "spring", "type": "SpringBootApplicationConfigurationType", "profiles": ["local"]},
                        {"name": "Frontend", "kind": "npm", "type": "js.build_tools.npm", "profiles": []}],
            "compose": [{"file": "/home/demo/work/dlp-core/docker-compose.yml", "rel": "dlp-core/docker-compose.yml", "services": ["oracle", "mssql", "postgres"]}]}
