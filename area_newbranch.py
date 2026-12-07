"""Branch aus dem Ticket (2026.49.9, Wunsch vom 04.12.): «Branch anlegen» im Detail-Panel und in der Mitte.

Name nach Muster (Einstellung `universes.new_branch_pattern`, Standard `feature/{key}`), in den Repos, die du anhakst:
der Checkout des MR-Projekts, die Module des Aggregators (wie im Dialog «Universum») und die Checkouts deiner Projekte.
Angelegt wird lokal, vom Ziel-Branch (vorher `git fetch origin <ziel>`, wenn gewünscht). tinyops schaltet deinen Checkout
nicht um und pusht nie; der Push-Befehl steht zum Kopieren da. Nur am Rechner (routes.py: /api/branch/ nicht von Geräten).
Bereich von App; Aufrufe in andere Bereiche stehen in USES."""
import fnmatch
import json
import os
import re
import shlex
from pathlib import Path

import universe
import workspaces
from common import UserError

DEFAULT_NEW = "feature/{key}"
KEY_RE = re.compile(r"^[A-Z][A-Z0-9_]{0,30}-\d{1,9}$")
PROTECTED = ("main", "master", "develop", "release/*", "hotfix/*", "HEAD")   # solche Namen legt tinyops nie an (wie E12)
TARGETS = ("develop", "main", "master")
SAFE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]{0,199}$")   # Review: nur diese Zeichen, kein Refspec (+, :), keine Option (-), nichts für die Shell


def push_cmd(repo, name):
    """Kopierbarer Push-Befehl, für die Shell gequotet (Review: Pfad oder Name dürfen keinen zweiten Befehl ergeben)."""
    return shlex.join(["git", "-C", repo, "push", "-u", "origin", name])


def new_name(pattern, key):
    """Name aus dem Muster: {key} wird der Ticket-Key, {key_lower} klein. Leer, wenn das Muster keinen Key braucht und keiner da ist."""
    p = (pattern or DEFAULT_NEW).strip()
    return p.replace("{key_lower}", key.lower()).replace("{key}", key)


def protected(name):
    return any(fnmatch.fnmatchcase(name, p) for p in PROTECTED)


class NewBranchArea:
    USES = {"area_ide": ("_repo_of",), "area_universe": ("_uni_cfg", "_uni_branches")}

    def _nb_repos(self, src):
        """Welche Repos in Frage kommen: zuerst das Repo des MR (falls bekannt), dann die Module des Aggregators,
        dann die Checkouts der eingerichteten Projekte. Nur Ordner mit .git; jeder Pfad einmal. [(Pfad, Herkunft)]"""
        out, seen = [], set()

        def add(p, why):
            if not p:
                return
            rp = Path(os.path.expanduser(str(p))).resolve()
            if str(rp) not in seen and (rp / ".git").exists():
                seen.add(str(rp))
                out.append((str(rp), why))
        if src.get("kind") == "mr":
            try:
                add(self._repo_of("github" if src.get("host") == "github" else "gitlab", int(src.get("project_id"))), "mr")
            except (TypeError, ValueError):
                pass
        uc = self._uni_cfg()
        v = (uc.get("variants") or [None])[0]
        tpl = (v or {}).get("template") or ""
        if not tpl:
            tpls = universe.find_templates([x["path"] for x in workspaces.roots_of(self.cfg)], depth=3)
            tpl = tpls[0] if tpls else ""
        tpl = os.path.expanduser(tpl)
        if tpl and universe.is_template(tpl):
            for m in universe.modules_of((Path(tpl) / "pom.xml").read_text(encoding="utf-8")):
                add(Path(tpl) / m.rstrip("/"), "aggregator")
        for pid in sorted(self.proj_cfg):
            add(self._repo_of("gitlab", pid), "projekt")
        return out[:30]

    def _nb_target(self, repo, names):
        """Ziel-Branch: worauf origin/HEAD zeigt, sonst develop, main oder master, was es gibt."""
        rc, out, _ = self._git(repo, "symbolic-ref", "--quiet", "--short", "refs/remotes/origin/HEAD")
        if not rc and out.startswith("origin/"):
            return out[7:]
        return next((t for t in TARGETS if t in names), (names[0] if names else ""))

    def _nb_key(self, raw):
        key = str(raw or "").strip().upper()
        if not KEY_RE.match(key):
            raise UserError("Ticket-Key fehlt oder ist ungültig.")
        return key

    def branch_new_prepare(self, q):
        """Für den Dialog: Name nach Muster, je Repo Ziel-Branch, ob es den Branch schon gibt, und was vorgewählt ist."""
        key = self._nb_key(q("key"))
        pattern = self._uni_cfg().get("new_branch_pattern") or DEFAULT_NEW
        name = new_name(pattern, key)
        if self.demo:
            return _demo(key, name, pattern)
        try:
            src = json.loads(q("src") or "{}")
        except ValueError:
            src = {}
        rows = []
        for path, why in self._nb_repos(src if isinstance(src, dict) else {}):
            cur, bs = self._uni_branches(path)
            names = [b["name"] for b in bs]
            have = next((b for b in bs if b["name"] == name), None)
            rows.append({"name": Path(path).name, "path": path, "why": why, "current": cur, "target": self._nb_target(path, names),
                         "branches": [n for n in names if not n.startswith(("feature/", "bugfix/", "agent/"))][:40],
                         "exists": "lokal" if have and have["local"] else ("origin" if have else ""), "pick": why == "mr"})
        return {"key": key, "name": name, "pattern": pattern, "repos": rows}

    def branch_new(self, b):
        """Legt den Branch in den gewählten Repos an. Nie umschalten, nie pushen, nie einen bestehenden Branch ändern."""
        key = self._nb_key(b.get("key"))
        name = str(b.get("name") or "").strip()
        if not SAFE.match(name) or protected(name):
            raise UserError("Diesen Branch-Namen legt tinyops nicht an: %s" % (name or "(leer)"))
        want = [r for r in (b.get("repos") or [])[:30] if isinstance(r, dict)]
        if not want:
            raise UserError("Kein Repo gewählt.")
        if self.demo:
            res = [{"name": Path(str(r.get("path"))).name, "ok": True, "state": "angelegt", "base": "origin/" + str(r.get("target") or "develop"),
                    "push": push_cmd(str(r.get("path")), name)} for r in want]
            return {"name": name, "results": res, "push": "\n".join(x["push"] for x in res), "demo": True}
        known = {p for p, _ in self._nb_repos(b.get("src") if isinstance(b.get("src"), dict) else {})}
        res = []
        for r in want:
            path = str(Path(os.path.expanduser(str(r.get("path") or ""))).resolve())
            if path not in known:
                raise UserError("%s ist kein Repo aus der Liste." % (r.get("path") or "?"))
            res.append(self._nb_one(path, name, str(r.get("target") or "").strip(), bool(b.get("fetch", True))))
        ok = [x for x in res if x["ok"]]
        self.audit("branch.new", key, name=name, repos=len(res), created=sum(1 for x in res if x["state"] == "angelegt"),
                   failed=len(res) - len(ok), ok=bool(ok))
        return {"name": name, "results": res, "push": "\n".join(x["push"] for x in ok if x.get("push"))}

    def _nb_one(self, repo, name, target, fetch):
        out = {"name": Path(repo).name, "path": repo, "ok": False, "state": "", "base": "", "push": "", "note": ""}
        if self._git(repo, "check-ref-format", "--branch", name)[0]:
            out["state"] = "Name ungültig"
            return out
        if not self._git(repo, "show-ref", "--verify", "--quiet", "refs/heads/" + name)[0]:
            out.update(ok=True, state="gibt es schon", push=push_cmd(repo, name))
            return out
        if target and (not SAFE.match(target) or self._git(repo, "check-ref-format", "--branch", target)[0]):
            out["state"] = "Ziel-Branch ungültig"           # Review: geprüft, bevor git ihn als Refspec oder Option sieht
            return out
        if fetch and target:
            ref = "+refs/heads/%s:refs/remotes/origin/%s" % (target, target)   # nur den Ziel-Branch, nur in origin/<ziel>
            rc, _, err = self._git(repo, "fetch", "--no-tags", "origin", ref, timeout=120, env={"GIT_TERMINAL_PROMPT": "0"})
            if rc:
                out["note"] = "Abholen ging nicht (%s); Stand von zuletzt." % err[:120]
        if not self._git(repo, "show-ref", "--verify", "--quiet", "refs/remotes/origin/" + name)[0]:
            rc, _, err = self._git(repo, "branch", "--track", name, "origin/" + name)
            out["base"], state = "origin/" + name, "von origin übernommen"
        else:
            if not target:
                out["state"] = "Ziel-Branch fehlt"
                return out
            base = next((ref for ref, full in (("origin/" + target, "refs/remotes/origin/" + target), (target, "refs/heads/" + target))
                         if not self._git(repo, "show-ref", "--verify", "--quiet", full)[0]), "")
            if not base:
                out["state"] = "Ziel-Branch %s gibt es nicht" % target
                return out
            rc, _, err = self._git(repo, "branch", "--no-track", name, base)
            out["base"], state = base, "angelegt"
        if rc:
            out["state"] = "nicht angelegt: %s" % err[:200]
            return out
        out.update(ok=True, state=state, push=push_cmd(repo, name))
        return out


def _demo(key, name, pattern):
    rows = [{"name": n, "path": "/home/demo/work/" + n, "why": w, "current": "develop", "target": "develop", "branches": ["develop", "main"],
             "exists": "", "pick": w == "mr"} for n, w in (("dlp-core", "mr"), ("dlp-web", "aggregator"), ("dlp-mail", "projekt"))]
    return {"key": key, "name": name, "pattern": pattern, "repos": rows, "demo": True}
