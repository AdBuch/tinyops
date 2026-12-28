"""Universen (0.49): ein Ticket-Stand mit seinen Anwendungen und Umsystemen, in IntelliJ unter einem Namen.

Bereich von App. Die Dateien baut universe.py (rein); hier: Varianten aus den Einstellungen, Worktree holen (wie «In IntelliJ
öffnen»), anlegen, Umsysteme hoch und runter (auf Klick, `docker compose -p tinyops-<name>`; seit 2026.52.4 startet auch ein lokaler Agent mit
`tinyops-env starten` die Umsysteme seiner Aufgabe, Regeln in unienv; seit 2026.53.3 legt er mit `tinyops-env anlegen` das Universum
seiner Aufgabe an, Regeln in unicreate), IntelliJ öffnen, entfernen.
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

import agent_scripts
import tlog
import unibuild
import unicreate
import unienv
import unifollow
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
        if "load" in v:                         # 2026.50.2: welche Repos die Vorlage lädt; ohne den Schlüssel gilt das alte «alles ausser drop»
            out[-1]["load"] = lst("load", 30)
    return out


class UniverseArea:
    USES = {"area_ide": ("ide_open", "run_checkout", "_launch_ide", "_repo_of", "_run_src")}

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
        items, follow = [], unifollow.load(self.store.kv_get(unifollow.KV))
        for u in self.store.uni_all():
            p = Path(u.get("path") or "")
            j = jobs.get(u["name"]) or {}
            items.append(dict(u, exists=(p / universe.MARK).is_file(), job=j.get("state") or "", log=j.get("log") or "",
                              up=u.get("up") and j.get("state") != "stoppt", follow=unifollow.view(follow, u["name"])))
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
        edit = self._uni_edit_of(q("edit")) if q("edit") and not self.demo else None
        if edit:
            key = key or edit["u"].get("key") or ""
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
        tpl = os.path.expanduser(str(q("template") or (edit and edit["u"].get("template")) or (v or {}).get("template") or (tpls[0] if tpls else "")))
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
            row = {"name": rp.name, "path": str(rp), "exists": (rp / ".git").exists(), "current": "", "branches": []}
            if row["exists"]:
                row["current"], row["branches"] = self._uni_branches(str(rp))
            if src_repo and rp.name == src_repo:
                row["source"] = src.get("kind")
            out["repos"].append(row)
        universe.default_picks(out["repos"], key, pattern, v, src_repo, src.get("kind") or "")
        if edit:                                    # 2026.50.2: weitermachen, wo du warst: deine Auswahl von damals
            for row in out["repos"]:
                if row["name"] in edit["picks"]:
                    row["pick"] = edit["picks"][row["name"]]
            out["edit"] = {"name": edit["name"], "sel": edit["sel"], "mode": edit.get("mode") or "kopie"}
        out["git"] = bool(self._uni_tpl_git(tpl))
        return out

    # -- 2026.50.2: Aggregator als Worktree. Adapter für git; die Regeln (was umgebogen wird) stehen in universe.plan(inplace=True).
    def _uni_tpl_git(self, tpl):
        """Ist der Aggregator selbst die Wurzel eines Git-Repos? Dann wird das Universum ein Worktree davon."""
        if not (Path(tpl) / ".git").exists():
            return ""
        rc, out, _ = self._git(tpl, "rev-parse", "--show-toplevel")
        return out.strip() if not rc and os.path.realpath(out.strip()) == os.path.realpath(tpl) else ""

    def _uni_edit_of(self, name):
        """Gespeicherte Auswahl eines Universums; ältere (vor 2026.50.2) aus ihren Angaben je Repo zurückgelesen."""
        u = self._uni_get(name)
        picks = u.get("picks")
        if not picks:
            picks = {}
            for rn, lab in (u.get("repos") or {}).items():
                picks[rn] = ({"kind": "release"} if lab == "Release (Maven)" else {"kind": "checkout"} if lab == "dein Checkout"
                             else {"kind": "branch", "ref": lab} if rn in (u.get("swap") or {}) or lab else {"kind": "checkout"})
        sel = u.get("sel") or {"configs": u.get("configs") or [], "profiles": [], "compose": []}
        return {"name": u["name"], "picks": picks, "sel": sel, "mode": u.get("mode") or "kopie", "u": u}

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
        (dein Checkout, ein Branch, der MR, der Lauf oder nicht laden = Release aus Maven). Öffnet IntelliJ, wenn gewünscht."""
        return self._uni_build(b, None)

    def universe_update(self, b):
        """2026.50.2: ein bestehendes Universum mit neuer Auswahl, im selben Ordner mit demselben Port-Block: weitere Repos dazunehmen,
        Branches wechseln, Run-Configs ändern. Worktrees, die es selbst angelegt hat, bleiben, bis das Universum entfernt wird."""
        if self.demo:
            return dict(self._uni_build(b, None), hint="Demo: nichts geändert.")
        return self._uni_build(b, self._uni_get(b.get("name")))

    def _uni_build(self, b, old, active=False):
        """Ganz oder gar nicht (2026.50.2, Rückmeldung vom 09.12.: nach «Name gibt es schon» und einem zweiten Versuch liess sich
        das Universum nicht öffnen): schlägt etwas fehl, räumt tinyops weg, was dieser Versuch angelegt hat.
        Slot 3 (2026.52.2): die Schritte stehen in unibuild.build; hier nur Demo, Adapter und das Zurücknehmen."""
        if self.demo:
            return {"name": universe.slug(b.get("name") or "demo"), "path": "/home/demo/work/.tinyops-wt/u-demo", "launched": False,
                    "hint": "Demo: nichts angelegt.", "ports": [], "warnings": []}
        progress = unibuild.Progress()
        try:
            return unibuild.build(b, old, self._uni_ports(old, active), progress)
        except Exception as e:
            ok = progress.rollback(lambda why: log.warning("Universum: Zurücknehmen unvollständig: %s", scrub(why)))
            # 2026.53.3 (Review vom 28.12., 2. Runde): ein sicherer Fehlschlag nur, wenn noch nichts nach aussen geschrieben war; was
            # ab «quellen» schiefgeht, kann Worktrees, Checkouts oder Ordner hinterlassen haben, auch wenn die Rücknahme nichts meldet
            e.undo_ok = ok and progress.wrote_nothing
            log.info("Universum: abgebrochen bei «%s» (fertig: %s)", progress.failed_at, ", ".join(progress.done) or "nichts")
            raise

    def _uni_ports(self, old, active=False):
        """Adapter für unibuild: git, Store, IntelliJ und Audit dieser App. active: der Lauf als Quelle darf noch laufen (tinyops-env anlegen)."""
        return unibuild.Ports(
            variants={v["id"]: v for v in self._uni_cfg().get("variants") or []},
            have=[u for u in self.store.uni_all() if not old or u["name"] != old["name"]],
            clean=clean_variants,
            src_repo=self._uni_src_repo,
            branch_wt=self._uni_branch_wt,
            drop_wt=lambda rp, path: self._git(rp, "worktree", "remove", "--force", path),
            ide_open=lambda mr: self.ide_open(mr, launch=False),
            run_checkout=(lambda run: self.run_checkout(run, launch=False, active=True)) if active else (lambda run: self.run_checkout(run, launch=False)),
            run_ticket=lambda run: (self.store.agent_run(run) or {}).get("ticket") or "",
            tpl_git=self._uni_tpl_git,
            tpl_wt_add=lambda tpl, udir: self._git(tpl, "worktree", "add", "--detach", str(udir), "HEAD", timeout=180)[::2],
            tpl_wt_drop=lambda tpl, udir: self._git(tpl, "worktree", "remove", "--force", str(udir)),
            render=self._uni_render if shutil.which("docker") else None,
            unwrite=self._uni_unwrite,
            hide=self._uni_hide,
            save=self.store.uni_set,
            launch=self._launch_ide,
            audit=self.audit,
            max_open=MAX_OPEN)

    def _uni_hide(self, udir, rels):
        """Worktree-Modus: was tinyops in Dateien des Aggregators umbiegt, soll `git status` nicht als deine Änderung zeigen
        (skip-worktree). Eigene neue Dateien (compose.yaml, universe.env …) bleiben unversioniert. Nur in diesem Worktree."""
        rc, out, _ = self._git(str(udir), "ls-files", "-z", "--", *rels) if rels else (1, "", "")
        tracked = [x for x in out.split("\0") if x] if not rc else []
        if tracked:
            self._git(str(udir), "update-index", "--skip-worktree", "--", *tracked)

    def _uni_unwrite(self, old, udir, keep):
        """Beim Bearbeiten: was tinyops beim letzten Mal geschrieben hat und jetzt nicht mehr braucht, zurück auf den Stand des Aggregators
        (versionierte Dateien) oder weg (eigene Dateien)."""
        for rel in old.get("written") or []:
            if rel in keep:
                continue
            f = Path(udir) / rel
            if old.get("mode") == "worktree" and not self._git(str(udir), "ls-files", "--error-unmatch", "--", rel)[0]:
                self._git(str(udir), "update-index", "--no-skip-worktree", "--", rel)
                self._git(str(udir), "checkout", "--", rel)
            elif f.is_file() and rel != universe.MARK:
                f.unlink()

    # -- 2026.51.11: nach jedem Entwickeln-Lauf nachziehen (Regeln in unifollow.py; hier nur Datenbank und git)
    def universe_follow_tick(self):
        """Vom Wächter: Repos aus einem Lauf auf den Stand des jüngsten fertigen Entwickeln-Laufs derselben Aufgabe bringen."""
        if self.demo or not getattr(self, "agents", None):
            return []
        try:
            return self._uni_follow()
        except Exception as e:                         # noqa: BLE001  der Wächter macht danach weiter (Aufräumen, Bericht)
            log.warning("Universen nachziehen: %s", scrub(str(e)))
            return []

    def _uni_follow(self):
        unis = self.store.uni_all()
        state = unifollow.forget(unifollow.load(self.store.kv_get(unifollow.KV)), [u["name"] for u in unis])
        due = unifollow.due(unis, lambda key: self.store.agent_runs(ticket=key), self._uni_run_repo, state, time.time())
        for it in due:
            try:
                res = self._uni_pull(self.store.agent_run(it["run"]) or {}, it["path"])
            except Exception as e:                     # noqa: BLE001  auch SSH oder Agent weg: Versuch zählt, nächster in einer Stunde
                res = {"state": "fehler", "why": scrub(str(e))[:300]}
            state = unifollow.record(state, it, res, time.time())
            u = next((x for x in self.store.uni_all() if x["name"] == it["universe"]), None)    # inzwischen entfernt? dann nichts schreiben
            d = unifollow.apply(u, it, res) if u else None
            if d:
                self.store.uni_set(u["name"], d)
            self.audit("universe.follow", (u or {}).get("key") or it["universe"], ok=res["state"] != "fehler", name=it["universe"],
                       repo=it["repo"], run=it["run"], state=res["state"], sha=(res.get("sha") or "")[:12])
            log.info("Universum %s, %s: Lauf %d %s%s", it["universe"], it["repo"], it["run"], res["state"], (": " + res["why"]) if res.get("why") else "")
        self.store.kv_set(unifollow.KV, json.dumps(state, ensure_ascii=False))
        if due and hasattr(self, "hub"):
            self.hub.publish("universe")
        return due

    def _uni_run_repo(self, run):
        """Name des Repos eines Laufs, wie ihn der Aggregator kennt (Ordnername deines Checkouts)."""
        if run.get("project_id") is None:
            return ""
        r = self._repo_of("gitlab", run["project_id"])
        return Path(r).name if r else ""

    def _uni_own_wt(self, clone, path):
        """Ist path die Wurzel eines eigenen, zusätzlichen Worktrees von clone (nicht der Checkout selbst, kein Unterordner davon,
        kein fremdes Repo)? Review vom 20.12.: nur das gemeinsame Git-Verzeichnis zu vergleichen liess einen Unterordner des
        Checkouts durch."""
        real = os.path.realpath(path)
        rc, top, _ = self._git(path, "rev-parse", "--show-toplevel")
        if rc or os.path.realpath(top) != real:
            return False
        rc, out, _ = self._git(clone, "worktree", "list", "--porcelain")
        wts = [os.path.realpath(x[len("worktree "):]) for x in out.splitlines() if x.startswith("worktree ")] if not rc else []
        return real in wts[1:] and real != os.path.realpath(clone)          # der erste Eintrag ist der Checkout selbst

    def _uni_pull(self, run, path):
        """Stand eines Laufs in den Worktree eines Universums holen: Branch des Laufs nach refs/tinyops/run-<Nr> holen, dann
        `checkout --detach` auf dessen Commit. Nur in einem Worktree deines Checkouts, nur ohne geänderte Dateien."""
        if not run:
            return {"state": "bleibt", "why": "Lauf gibt es nicht mehr"}
        clone = self._repo_of("gitlab", run["project_id"]) if run.get("project_id") is not None else ""
        if not clone or not Path(path).is_dir():
            return {"state": "bleibt", "why": "Worktree fehlt" if clone else "kein lokaler Checkout für dieses Projekt"}
        if not self._uni_own_wt(clone, path):
            return {"state": "bleibt", "why": "kein Worktree deines Checkouts; tinyops ändert ihn nicht"}
        rc, dirty, err = self._git(path, "status", "--porcelain", "--untracked-files=no")
        if rc:
            return {"state": "fehler", "why": "git status: %s" % err[:200]}
        if dirty.strip():
            return {"state": "bleibt", "why": "%d geänderte Dateien; nicht nachgezogen" % len(dirty.splitlines())}
        branch, src, env, _ = self._run_src(run)
        if not branch:
            return {"state": "bleibt", "why": "Lauf ohne eigenen Branch (gemeinsamer Ordner oder Export)"}
        ref = "refs/tinyops/run-%d" % int(run["id"])
        rc, _, err = self._git(clone, "fetch", "--no-tags", src, "+%s:%s" % (branch, ref), timeout=180, env=env)
        if rc:
            return {"state": "fehler", "why": "Branch %s nicht geholt: %s" % (branch, err[:200])}
        _, sha, _ = self._git(clone, "rev-parse", ref)
        _, head, _ = self._git(path, "rev-parse", "HEAD")
        if sha and sha == head:
            return {"state": "aktuell", "sha": sha}
        rc, _, err = self._git(path, "checkout", "-q", "--no-overwrite-ignore", "--detach", sha, timeout=120)   # Review vom 20.12.
        if rc:
            return {"state": "fehler", "why": "checkout: %s" % err[:200], "sha": sha}
        return {"state": "nachgezogen", "sha": sha}

    # -- 2026.52.3: was `tinyops-env` im Lauf zeigt. Port für agents.Service.run_files; Regeln und Text in unienv, hier nur Daten holen.
    def universe_run_files(self, r):
        if self.demo or not r:
            return {}
        try:
            txt = self._uni_text(r, unienv.of_task(self.store.uni_all(), r.get("ticket")))
            local = self.agents.agent(r["agent"]).get("connection") == "local" if r.get("agent") and getattr(self, "agents", None) else False
        except Exception as e:          # eine Zugabe für den Lauf; sie darf keinen Start aufhalten
            log.warning("Universum für Lauf %s: %s", r.get("id"), scrub(e))
            return {}
        out = {unienv.FILE: txt} if txt else {}
        if local:                       # 2026.53.3: das Skript sagt Agenten anderswo gleich, dass anlegen hier nicht geht (entscheiden tut unienv.handle)
            out[unienv.LOCAL] = "1"
        return out

    # -- 2026.52.4: `tinyops-env starten` aus einem Lauf. Regeln in unienv.step; hier nur Dateien des Laufs, kv und «Starten».
    def universe_request_tick(self):
        """Vom Wächter: Bitten laufender lokaler Läufe lesen, Umsysteme starten, antworten. Gibt die Antworten zurück (für Tests)."""
        if self.demo or not getattr(self, "agents", None):
            return []
        try:
            return self._uni_requests()
        except Exception as e:                         # noqa: BLE001  der Wächter macht danach weiter
            log.warning("Universum aus dem Lauf starten: %s", scrub(str(e)))
            return []

    def _uni_requests(self):
        svc, raw_kv = self.agents, self.store.kv_get(unienv.KV)
        data, live, out = unienv.load(raw_kv), set(), []
        for r in self.store.agent_runs(status="läuft"):
            try:
                local = svc.agent(r["agent"]).get("connection") == "local"     # entscheidet unienv.step; hier nur aus der Konfiguration gelesen
            except Exception:                          # noqa: BLE001  Agent aus der Konfiguration entfernt: poll räumt den Lauf ab
                continue
            rid = str(r["id"])
            live.add(rid)
            req = unienv.parse_request(agent_scripts.read_run_file(svc.run_dir, r["id"], unienv.REQ))
            if not req and not (data.get(rid) or {}).get("pending") and not (data.get(rid) or {}).get("unsent"):
                continue
            alle = self.store.uni_all()
            mine, old = unienv.of_task(alle, r.get("ticket")), data.get(rid)
            ctx = {"ticket": r.get("ticket") or "", "variants": self._uni_cfg().get("variants") or [], "have": [u["name"] for u in alle], "max": MAX_OPEN}
            entry, reply, todo = unienv.handle(req, old, mine, self._uni_jobs(), ctx, local=local)
            start = todo[1] if todo and todo[0] == "starten" else None
            if todo and todo[0] == "anlegen":          # 2026.53.3: wie beim Starten erst festhalten, dann der Auftrag (im Thread)
                data[rid] = entry
                raw_kv = json.dumps(data, sort_keys=True)
                self.store.kv_set(unienv.KV, raw_kv)
                self._uni_create_for(r, todo[1], (req or {}).get("reason", ""))
            if todo and todo[0] == "zeigen" and not agent_scripts.write_run_reply(svc.run_dir, r["id"], unienv.FILE, self._uni_text(r, mine)):
                continue                               # erst das neue Universum in $R/<nr>.universe, dann die Antwort; sonst in 30 s
            if start:
                data[rid] = entry                      # Review vom 27.12.: Start und «pending» erst dauerhaft festhalten, dann docker
                raw_kv = json.dumps(data, sort_keys=True)
                self.store.kv_set(unienv.KV, raw_kv)
                try:
                    self._uni_compose(self._uni_get(start), "up", actor="agent", run=r["id"], reason=(req or {}).get("reason", ""))
                except UserError as e:                 # fährt gerade, keine Umsysteme mehr: nichts gestartet, sofort antworten
                    entry, reply = unienv.start_failed(entry, str(e))
                    data[rid] = entry                  # erst festhalten, dann antworten (sonst später eine zweite, andere Antwort)
                    raw_kv = json.dumps(data, sort_keys=True)
                    self.store.kv_set(unienv.KV, raw_kv)
            if reply and not agent_scripts.write_run_reply(svc.run_dir, r["id"], "%s.%d" % (unienv.RES, reply[0]), reply[1]):
                if entry.get("unsent"):                # festgehaltene Antwort (start_failed) bleibt, bis sie geschrieben ist
                    data[rid] = entry
                continue                               # nicht geschrieben: nächster Versuch in 30 s
            data[rid] = unienv.sent(entry)
            if reply:
                out.append((r["id"],) + reply)
        data = {k: v for k, v in data.items() if k in live}
        new = json.dumps(data, sort_keys=True)
        if new != (raw_kv or "{}"):
            self.store.kv_set(unienv.KV, new)
        return out

    def _uni_text(self, r, mine):
        follow = unifollow.load(self.store.kv_get(unifollow.KV))
        return unienv.text(mine, r.get("ticket"), self._uni_jobs(), {u["name"]: unifollow.view(follow, u["name"]) for u in mine})

    def _uni_create_for(self, r, plan, reason):
        """2026.53.3: Adapter für unicreate.work: Vorwahl wie im Dialog, Anlegen wie «Anlegen», Audit; im eigenen Thread."""
        ports = unicreate.Ports(
            prepare=lambda key, variant, src: self.universe_prepare({"key": key, "variant": variant, "src": json.dumps(src)}.get),
            create=lambda b: self._uni_build(b, None, active=True), jobs=self._uni_jobs(), audit=self.audit, scrub=scrub,
            notify=lambda: self.hub.publish("universe") if hasattr(self, "hub") else None)
        unicreate.mark(ports.jobs, plan, r.get("ticket"))
        threading.Thread(target=unicreate.work, args=(plan, r.get("ticket") or "", r["id"], reason, ports), name="universe-create", daemon=True).start()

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

    def _uni_compose(self, u, action, actor="du", **det):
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
            self.audit("universe." + action, u.get("key") or u["name"], ok=ok, actor=actor, name=u["name"], **det)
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
        if p.exists() and u.get("mode") == "worktree":           # 2026.50.2: Worktree des Aggregators
            rc, st, _ = self._git(str(p), "status", "--porcelain", "--untracked-files=no")
            if (rc or st.strip()) and not force:
                err = UserError("Im Aggregator-Worktree von «%s» hast du selbst etwas geändert:\n%s\nTrotzdem entfernen? Die Änderungen gehen verloren."
                                % (u["name"], st.strip()[:300]))
                err.data = {"force": True}
                raise err
            rc, _, er = self._git(u.get("template") or str(p.parent.parent), "worktree", "remove", "--force", str(p), timeout=120)
            if rc:
                raise UserError("Worktree des Aggregators nicht entfernt: %s" % scrub(er)[:300])
        elif p.exists():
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
        rows.append({"name": rn, "path": "/home/demo/work/" + rn, "exists": True, "current": "develop", "branches": bs})
    universe.default_picks(rows, key, pattern)                 # 2026.50.2: Standard «nicht laden», passende Branches als Vorschlag
    v = _demo()["variants"]
    return {"key": key, "pattern": pattern, "variants": v, "variant": None, "templates": [x["template"] for x in v], "roots": ["/home/demo/work"],
            "template": t, "repos": rows, "docker": True, "max": MAX_OPEN, "open": 1, "git": True}


def _demo_template():
    return {"path": "/home/demo/work/dlp-universe", "name": "dlp-universe", "modules": ["../dlp-core", "../dlp-web"], "repos": ["dlp-core", "dlp-web"],
            "configs": [{"name": "Backend", "kind": "spring", "type": "SpringBootApplicationConfigurationType", "profiles": ["local"]},
                        {"name": "Frontend", "kind": "npm", "type": "js.build_tools.npm", "profiles": []}],
            "compose": [{"file": "/home/demo/work/dlp-core/docker-compose.yml", "rel": "dlp-core/docker-compose.yml", "services": ["oracle", "mssql", "postgres"]}]}
