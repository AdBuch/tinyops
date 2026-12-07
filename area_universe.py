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
from secretstore import child_env, scrub

DEFAULT_NEW = "feature/{key}"   # 2026.49.9: Muster für «Branch anlegen» (area_newbranch)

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
    USES = {"area_ide": ("ide_open", "run_checkout", "_launch_ide", "_repo_of")}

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
                "branch_pattern": self._uni_cfg().get("branch_pattern") or universe.DEFAULT_PATTERN,
                "new_branch_pattern": self._uni_cfg().get("new_branch_pattern") or DEFAULT_NEW,
                "templates": universe.find_templates(roots, depth=3) if full else [], "roots": roots, "docker": bool(shutil.which("docker"))}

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
        bp = str(b.get("branch_pattern") if b.get("branch_pattern") is not None else self._uni_cfg().get("branch_pattern") or "").strip()[:200]
        nb = str(b.get("new_branch_pattern") if b.get("new_branch_pattern") is not None else self._uni_cfg().get("new_branch_pattern") or "").strip()[:200]
        if nb and ("{key" not in nb or nb.startswith("-") or " " in nb):      # 2026.49.9: Muster für «Branch anlegen»
            err = UserError("Muster für neue Branches braucht {key} und keine Leerzeichen, z. B. feature/{key}.")
            err.data = {"errors": {"universes.new_branch_pattern": str(err)}}
            raise err
        disk["universes"] = dict(disk.get("universes") or {}, variants=vs, branch_pattern=bp or universe.DEFAULT_PATTERN,
                                 new_branch_pattern=nb or DEFAULT_NEW)
        settings.write_config(self.config_path, disk)
        self.audit("universe.variants", "", count=len(vs))
        self.reload()
        return {"saved": True, "variants": vs, "branch_pattern": bp or universe.DEFAULT_PATTERN, "new_branch_pattern": nb or DEFAULT_NEW}

    # -- anlegen
    def _uni_render(self, file):
        """`docker compose config` für eine Datei, im Ordner der Datei (dort liegt ihre .env)."""
        try:
            r = subprocess.run(["docker", "compose", "-f", file, "config", "--format", "json"], cwd=str(Path(file).parent), capture_output=True,
                               text=True, timeout=60, stdin=subprocess.DEVNULL, env=child_env())
        except (OSError, subprocess.TimeoutExpired) as e:
            raise UserError("docker compose config für %s: %s" % (Path(file).name, e))
        if r.returncode:
            raise UserError("docker compose config für %s: %s" % (Path(file).name, scrub(r.stderr.strip())[:300]))
        return json.loads(r.stdout or "{}")

    # -- 0.49.1: alles für den Dialog «Universum»: Aggregator, Run-Configs, Compose, je Repo die Branches mit Vorwahl
    def _uni_branches(self, repo):
        """Lokale und entfernte Branches (origin), neueste zuerst, und worauf dein Checkout steht."""
        rc, out, _ = self._git(repo, "for-each-ref", "--sort=-committerdate", "--format=%(refname)\t%(committerdate:unix)",
                               "refs/heads", "refs/remotes/origin")
        by = {}
        for ln in (out.splitlines() if not rc else []):
            ref, _, d = ln.partition("\t")
            if ref.startswith("refs/heads/"):
                n, loc = ref[11:], True
            elif ref.startswith("refs/remotes/origin/") and not ref.endswith("/HEAD"):
                n, loc = ref[20:], False
            else:
                continue
            b = by.setdefault(n, {"name": n, "local": False, "remote": False, "date": 0})
            b["local" if loc else "remote"] = True
            b["date"] = max(b["date"], int(d) if d.isdigit() else 0)
        cur = self._git(repo, "rev-parse", "--abbrev-ref", "HEAD")[1]
        return cur, list(by.values())[:400]

    def _uni_wt_of(self, repo):
        """Branch → Ordner, für alle Worktrees des Repos (auch dein Checkout)."""
        rc, out, _ = self._git(repo, "worktree", "list", "--porcelain")
        res, path = {}, ""
        for ln in (out.splitlines() if not rc else []):
            if ln.startswith("worktree "):
                path = ln[9:]
            elif ln.startswith("branch refs/heads/"):
                res[ln[18:]] = path
        return res

    def _uni_src_repo(self, src):
        """Name des Repos, aus dem ein MR oder Lauf kommt (für die Vorwahl im Dialog)."""
        try:
            if src.get("kind") == "mr":
                r = self._repo_of("github" if src.get("host") == "github" else "gitlab", int(src.get("project_id")))
            elif src.get("kind") == "run":
                run = self.store.agent_run(int(src.get("run"))) or {}
                r = self._repo_of("gitlab", run["project_id"]) if run.get("project_id") is not None else ""
            else:
                return ""
        except (TypeError, ValueError, KeyError):
            return ""
        return Path(r).name if r else ""

    def universe_prepare(self, q):
        """Für den Dialog: Vorlagen, gewählter Aggregator mit Run-Configs und Compose-Diensten, je Repo die Branches,
        die zum Ticket passen, vorgewählt."""
        key = str(q("key") or "").strip()[:40]
        src = {}
        try:
            src = json.loads(q("src") or "{}")
        except ValueError:
            pass
        uc = self._uni_cfg()
        pattern = uc.get("branch_pattern") or universe.DEFAULT_PATTERN
        if self.demo:
            return _demo_prepare(key, pattern)
        vs = uc.get("variants") or []
        v = next((x for x in vs if x["id"] == q("variant")), None)
        roots = [x["path"] for x in workspaces.roots_of(self.cfg)]
        tpls = universe.find_templates(roots, depth=3)
        tpl = os.path.expanduser(str(q("template") or (v or {}).get("template") or (tpls[0] if tpls else "")))
        out = {"key": key, "pattern": pattern, "variants": vs, "variant": v, "templates": tpls, "roots": roots, "template": None,
               "repos": [], "docker": bool(shutil.which("docker")), "max": MAX_OPEN, "open": len(self.store.uni_all())}
        if not tpl:
            return out
        if not universe.is_template(tpl):
            out["error"] = "%s ist kein Aggregator: es braucht eine pom.xml mit Modulen unter ../ und Run-Configs (.idea/runConfigurations oder .run)." % tpl
            return out
        info = universe.template_info(tpl)
        out["template"] = info
        repos = [(Path(tpl) / m.rstrip("/")).resolve() for m in info["modules"]]
        src_repo = self._uni_src_repo(src)
        for rp in repos:
            row = {"name": rp.name, "path": str(rp), "exists": (rp / ".git").exists(), "current": "", "branches": [], "pick": {"kind": "checkout"}}
            if row["exists"]:
                row["current"], row["branches"] = self._uni_branches(str(rp))
                best = universe.match_branches(row["branches"], key, pattern)
                if best:
                    row["pick"] = {"kind": "branch", "ref": best}
            if rp.name in (v or {}).get("drop", []):
                row["pick"] = {"kind": "release"}
            if src_repo and rp.name == src_repo:
                row["source"] = src.get("kind")
                row["pick"] = {"kind": src.get("kind")}
            out["repos"].append(row)
        return out

    def universe_fetch(self, b):
        """Branches aller Repos eines Aggregators holen (`git fetch --prune origin`, nur lesend), parallel. Nur am Rechner."""
        if self.demo:
            return {"ok": True, "repos": 0}
        tpl = os.path.expanduser(str(b.get("template") or ""))
        if not universe.is_template(tpl):
            raise UserError("Kein Aggregator gewählt.")
        repos = [(Path(tpl) / m.rstrip("/")).resolve() for m in universe.modules_of((Path(tpl) / "pom.xml").read_text(encoding="utf-8"))]
        errs = []

        def fetch(rp):
            try:
                rc, _, err = self._git(str(rp), "fetch", "--prune", "--no-tags", "origin", timeout=120, env={"GIT_TERMINAL_PROMPT": "0"})
                if rc:
                    errs.append("%s: %s" % (rp.name, err[:160]))
            except UserError as e:
                errs.append("%s: %s" % (rp.name, e))
        ts = [threading.Thread(target=fetch, args=(rp,), daemon=True) for rp in repos if (rp / ".git").exists()]
        [t.start() for t in ts]
        [t.join(150) for t in ts]
        self.audit("universe.fetch", str(b.get("key") or ""), repos=len(ts), errors=len(errs))
        return {"ok": not errs, "repos": len(ts), "errors": errs}

    def _uni_branch_wt(self, repo, branch, uname):
        """Worktree für einen Branch: steht dein Checkout schon darauf oder gibt es einen Worktree dafür, wird der genommen;
        sonst ein neuer unter .tinyops-wt (lokaler Branch, oder neu verfolgt von origin). Ändert keinen bestehenden Branch, pusht nichts."""
        if not branch or branch.startswith("-") or self._git(repo, "check-ref-format", "--branch", branch)[0]:
            raise UserError("Ungültiger Branch-Name: %s" % branch)
        wts = self._uni_wt_of(repo)
        if branch in wts:
            return wts[branch], False
        path = str(Path(repo).parent / ".tinyops-wt" / ("%s-u-%s" % (Path(repo).name, uname)))
        if Path(path).exists():
            raise UserError("%s gibt es schon. Erst «Worktrees aufräumen» oder einen anderen Namen wählen." % path)
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        if not self._git(repo, "show-ref", "--verify", "--quiet", "refs/heads/" + branch)[0]:
            rc, _, err = self._git(repo, "worktree", "add", path, branch, timeout=180)
        elif not self._git(repo, "show-ref", "--verify", "--quiet", "refs/remotes/origin/" + branch)[0]:
            rc, _, err = self._git(repo, "worktree", "add", "--track", "-b", branch, path, "origin/" + branch, timeout=180)
        else:
            raise UserError("Branch %s gibt es in %s nicht (mehr). «Branches abholen»?" % (branch, Path(repo).name))
        if rc:
            raise UserError("Worktree für %s nicht angelegt: %s" % (branch, err[:300]))
        return path, True

    def universe_create(self, b):
        """Universum aus der Auswahl im Dialog: Aggregator, Run-Configs, Profile, Compose-Dienste und je Repo die Quelle
        (dein Checkout, ein Branch, der MR, der Lauf oder als Release aus Maven). Öffnet IntelliJ, wenn gewünscht."""
        if self.demo:
            return {"name": universe.slug(b.get("name") or "demo"), "path": "/home/demo/work/.tinyops-wt/u-demo", "launched": False,
                    "hint": "Demo: nichts angelegt.", "ports": [], "warnings": []}
        vs = {v["id"]: v for v in self._uni_cfg().get("variants") or []}
        v = vs.get(str(b.get("variant") or "")) or {}
        sel = {"configs": b.get("configs") if b.get("configs") is not None else v.get("configs") or [],
               "profiles": b.get("profiles") if b.get("profiles") is not None else v.get("profiles") or [],
               "compose": b.get("compose") if b.get("compose") is not None else v.get("compose") or []}
        sel = clean_variants([dict(sel, name="x", template="x")], {})[0]
        have = self.store.uni_all()
        name = universe.slug(b.get("name") or "", 30)
        if not universe.NAME_RE.match(name):
            raise UserError("Name: Kleinbuchstaben, Ziffern und Bindestrich.")
        if any(u["name"] == name for u in have):
            raise UserError("Ein Universum «%s» gibt es schon. Anderer Name, oder das alte zuerst entfernen." % name)
        if len(have) >= MAX_OPEN:
            raise UserError("Schon %d Universen. Erst eines entfernen; mehr gleichzeitig machen den Rechner langsam." % MAX_OPEN)
        tpl = os.path.expanduser(str(b.get("template") or v.get("template") or ""))
        if not universe.is_template(tpl):
            raise UserError("%s ist kein Aggregator mit Modulen (../) und Run-Configs." % (tpl or "Kein Aggregator gewählt;"))
        info = universe.template_info(tpl)
        src, key = b.get("source") or {}, str(b.get("key") or "")[:40]
        picks = b.get("repos") or {}
        if not picks and src.get("kind") in ("mr", "run"):                   # Aufruf wie 0.49.0: nur die Quelle eintauschen
            picks = {self._uni_src_repo(src): {"kind": src["kind"]}}
        swap, drop, made, warn, labels = {}, [], [], [], {}
        for rn in info["repos"]:
            pk = picks.get(rn) or {"kind": "checkout"}
            rp = str((Path(tpl).parent / rn).resolve())
            k = pk.get("kind")
            if k == "release":
                drop.append(rn)
                labels[rn] = "Release (Maven)"
            elif k == "branch":
                path, new = self._uni_branch_wt(rp, str(pk.get("ref") or ""), name)
                if os.path.realpath(path) != os.path.realpath(rp):
                    swap[rn] = path
                if new:
                    made.append([rp, path])
                labels[rn] = pk.get("ref")
            elif k == "mr" and src.get("kind") == "mr":
                r = self.ide_open({"host": src.get("host"), "project_id": src.get("project_id"), "iid": src.get("iid")}, launch=False)
                swap[rn] = r["path"]
                labels[rn] = "MR !%s @ %s" % (src.get("iid"), r["sha"][:8])
            elif k == "run" and src.get("kind") == "run":
                r = self.run_checkout(int(src.get("run")), launch=False)
                key = key or (self.store.agent_run(int(src.get("run"))) or {}).get("ticket") or ""
                swap[rn] = r["path"]
                labels[rn] = "Lauf %s" % src.get("run")
            else:
                labels[rn] = "dein Checkout"
        if not sel["configs"]:
            warn.append("Keine Run-Config gewählt; das Universum hat nur Aggregator und Umsysteme.")
        used = {u.get("slot") for u in have}
        slot = next(i for i in range(universe.SLOTS) if i not in used)
        udir = Path(tpl).parent / ".tinyops-wt" / ("u-" + name)
        title = "%s · %s" % (key or name, v.get("name") or info["name"])
        render = self._uni_render if shutil.which("docker") else None
        p = universe.plan(tpl, udir, name, title, slot, sel, swap=swap, drop=drop, render=render,
                          env_extra={"TINYOPS_TICKET": key} if key else None)
        universe.write(p, udir)
        data = {"path": str(udir), "title": title, "variant": v.get("id") or "", "variant_name": v.get("name") or info["name"], "slot": slot,
                "key": key, "swap": swap, "repos": labels, "made": made, "configs": sel["configs"], "ports": p["ports"], "compose": p["compose"],
                "warnings": warn + p["warnings"], "source": src.get("kind") or "auswahl", "up": False, "template": tpl}
        self.store.uni_set(name, data)
        launched, hint = self._launch_ide(str(udir)) if b.get("open", True) else (False, "")
        self.audit("universe.create", key or name, name=name, slot=slot, repos=labels, configs=len(sel["configs"]), compose=p["compose"])
        return dict(data, name=name, launched=launched, hint=hint)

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
                r = subprocess.run(argv, cwd=u["path"], capture_output=True, text=True, timeout=900, stdin=subprocess.DEVNULL, env=child_env())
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
                                   cwd=str(p), capture_output=True, text=True, timeout=300, stdin=subprocess.DEVNULL, env=child_env())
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
        kept = []
        for repo, wt in u.get("made") or []:                 # 0.49.1: eigene Worktrees nur, wenn sauber; der Branch bleibt
            if not Path(wt).exists():
                continue
            rc, st, _ = self._git(wt, "status", "--porcelain")
            if rc or st.strip() or self._git(repo, "worktree", "remove", wt)[0]:
                kept.append(wt)
        self.store.uni_delete(u["name"])
        self._uni_jobs().pop(u["name"], None)
        self.audit("universe.remove", u.get("key") or u["name"], name=u["name"], kept=len(kept))
        return {"ok": True, "kept": kept}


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
    return {"items": items, "variants": v, "max": MAX_OPEN, "templates": [x["template"] for x in v], "roots": ["/home/demo/work"], "docker": True,
            "branch_pattern": universe.DEFAULT_PATTERN, "new_branch_pattern": DEFAULT_NEW}


def _demo_prepare(key, pattern):
    t = _demo_template()
    t["repos"] = ["dlp-core", "dlp-web", "dlp-mail"]
    rows = []
    for rn, br in (("dlp-core", ["develop", "feature/%s-filter" % key if key else "feature/DLP-77-x", "main"]), ("dlp-web", ["develop", "main"]),
                   ("dlp-mail", ["develop", "feature/%s" % key if key else "bugfix/DLP-80", "main"])):
        bs = [{"name": n, "local": i != 1, "remote": True, "date": 1000 - i} for i, n in enumerate(br)]
        best = universe.match_branches(bs, key, pattern)
        rows.append({"name": rn, "path": "/home/demo/work/" + rn, "exists": True, "current": "develop", "branches": bs,
                     "pick": {"kind": "branch", "ref": best} if best else {"kind": "checkout"}})
    v = _demo()["variants"]
    return {"key": key, "pattern": pattern, "variants": v, "variant": None, "templates": [x["template"] for x in v], "roots": ["/home/demo/work"],
            "template": t, "repos": rows, "docker": True, "max": MAX_OPEN, "open": 1}


def _demo_template():
    return {"path": "/home/demo/work/dlp-universe", "name": "dlp-universe", "modules": ["../dlp-core", "../dlp-web"], "repos": ["dlp-core", "dlp-web"],
            "configs": [{"name": "Backend", "kind": "spring", "type": "SpringBootApplicationConfigurationType", "profiles": ["local"]},
                        {"name": "Frontend", "kind": "npm", "type": "js.build_tools.npm", "profiles": []}],
            "compose": [{"file": "/home/demo/work/dlp-core/docker-compose.yml", "rel": "dlp-core/docker-compose.yml", "services": ["oracle", "mssql", "postgres"]}]}
