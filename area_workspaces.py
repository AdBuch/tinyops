"""Workspaces: lokale Repos und Worktrees einlesen, abholen, aufräumen.

Bereich von App (0.38 aus server.py gelöst). Gemeinsames (cfg, store, Audit, Cache) kommt von App;
Aufrufe in andere Bereiche stehen in USES und werden von tests/test_areas.py geprüft."""

import json
import shutil
import subprocess
import threading
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import agent_ssh
import branchmap
import github
import tlog
import workspaces
import wtclean
from common import UserError
from demo import demo_workspaces, demo_worktrees
from secretstore import scrub

log = tlog.get("app")


class WorkspaceArea:
    # Aufrufe in andere Bereiche (tests/test_areas.py prüft, dass genau diese benutzt werden)
    USES = {"area_tickets": ("board_action",), "area_ide": ("_repo_of",), "area_universe": ("_uni_remove", "_uni_get")}

    # -- Workspaces (0.25): lokale Repos, ungepushte Arbeit, Worktrees der Agenten
    def _ws_projects(self):
        out = [{"pid": p["id"], "name": p.get("name") or str(p["id"]), "host": "gitlab", "full": p.get("path") or "", "repo_path": p.get("repo_path") or "",
                "agent_dir": p.get("agent_dir") or ""} for p in self.cfg.get("projects") or []]
        for r in (self.ghc.get("repos") or []):
            if r.get("id") and r.get("full"):
                out.append({"pid": github.pid_of(r["id"]), "name": r["full"].split("/")[-1], "host": "github", "full": r["full"],
                            "repo_path": r.get("repo_path") or "", "agent_dir": r.get("agent_dir") or ""})
        return out

    def _ws_hosts(self):
        gl = urllib.parse.urlparse(self.cfg.get("gitlab_url") or "").hostname or ""
        gh = urllib.parse.urlparse(self.ghc.get("api_url") or "").hostname or ""
        return {"gitlab": [gl.lower()] if gl else [], "github": [h for h in (gh.lower(), gh.lower().replace("api.", "", 1)) if h]}

    def _ws_scan(self):
        if self.demo:
            return demo_workspaces()
        roots = workspaces.roots_of(self.cfg)
        return workspaces.scan(roots, self._ws_hosts(), self._ws_projects(), int(self.wsc["depth"]), int(self.wsc["max_repos"]))

    def workspaces_state(self, fresh=False):
        """Stand der Workspaces. Der Scan läuft höchstens alle scan_minutes; fresh erzwingt ihn."""
        if not self.wsc["enabled"]:
            return {"enabled": False}
        with self.ws_lock:
            c = self.ws_cache
            if fresh or c is None or time.time() - c["ts"] > float(self.wsc["scan_minutes"]) * 60:
                c = self.ws_cache = self._ws_scan()
        ag = self.agents.view() if self.agents else {"agents": [], "projects": [], "runs": []}
        runs = {}
        for r in ag.get("runs") or []:
            if r.get("out_branch"):
                runs[r["out_branch"]] = {"id": r["id"], "status": r["status"], "agent": r.get("agent_name") or r.get("agent"), "ticket": r.get("ticket")}
        return dict(c, enabled=True, totals=workspaces.totals(c, float(self.wsc["stale_days"])), stale_days=self.wsc["stale_days"], runs=runs,
                    agents=[{"id": a["id"], "name": a["name"], "cloud": a["cloud"], "where": a.get("where", "")} for a in ag.get("agents") or []],
                    classes={p["id"]: p.get("data_class") for p in ag.get("projects") or []})

    def _ws_summary(self):
        """Für die Übersicht: Zahlen aus dem letzten Scan. Ist er alt, läuft im Hintergrund ein neuer."""
        if not self.wsc["enabled"]:
            return None
        c = self.ws_cache
        if (c is None or time.time() - c["ts"] > float(self.wsc["scan_minutes"]) * 60) and not self.ws_busy:
            self.ws_busy = True

            def run():
                try:
                    self.workspaces_state()
                except Exception as e:      # noqa: BLE001 - der Scan ist Zugabe
                    log.warning("Workspaces: %s", scrub(e))
                finally:
                    self.ws_busy = False
            threading.Thread(target=run, name="workspaces", daemon=True).start()
        return dict(workspaces.totals(c, float(self.wsc["stale_days"])), scanning=c is None) if c else {"scanning": True, "repos": 0, "todo": 0, "stale": []}

    def _ws_repo(self, path):
        def find():
            return next((x for x in (self.ws_cache or {}).get("repos") or [] if x["path"] == str(path or "")), None)
        r = find()
        if r is None:                       # 0.36: Scan gerade verworfen oder veraltet (7× im Bericht): einmal selbst neu einlesen
            self.workspaces_state(True)
            r = find()
        if r is None:
            raise UserError("Dieses Repo liegt nicht (mehr) unter deinen Workspace-Ordnern. Pfad verschoben oder gelöscht?")
        return r

    def workspaces_action(self, action, b):
        if not self.wsc["enabled"]:
            raise UserError("Workspaces sind ausgeschaltet.")
        r = self._ws_repo(b.get("path"))
        if action == "fetch":
            if self.demo:
                ok, err = True, ""
            else:
                ok, err = workspaces.fetch(r["path"])
            self.audit("workspace.fetch", r["name"], ok=ok, path=r["path"], error=err or None)
            if not ok:
                raise UserError(workspaces.fetch_hint(err))
            return self.workspaces_state(True)
        if action == "task":
            # Arbeit direkt aus dem Workspace vergeben: eine lokale Aufgabe anlegen, die der Agenten-Dialog dann zuweist
            if not r.get("project"):
                raise UserError("«%s» ist in tinyops kein eingerichtetes Projekt. Erst unter Einstellungen → Projekte aufnehmen, damit Datenklasse und Agenten-Regeln gelten." % r["name"])
            title = " ".join(str(b.get("title") or "").split())[:200]
            if not title:
                raise UserError("Was soll der Agent tun? Ein Satz genügt.")
            branch = str(b.get("branch") or r.get("head") or "")[:200]
            if branch and not any(x["name"] == branch for x in r["branches"]):
                raise UserError("Den Branch «%s» gibt es in diesem Repo nicht." % branch)
            key = self.board_action("add", {"title": title, "stage": "idea", "pool_id": None})["key"]
            self.audit("workspace.task", key, repo=r["name"], branch=branch, project_id=r["project"]["pid"])
            self.cache_t = 0.0
            return {"key": key, "title": title, "project_id": r["project"]["pid"], "branch": branch}
        if action == "wt_remove":
            # 0.35: Worktrees aufräumen (Wunsch: «AI erstellt Worktrees, die müssen wir auch tracken»). Nur saubere, nichts geht verloren.
            wt = str(b.get("worktree") or "")
            if not any(w["path"] == wt for w in r.get("worktrees") or []):
                raise UserError("Diesen Worktree gibt es in %s nicht (mehr). Einmal neu einlesen." % r["name"])
            ok, msg = (True, "Demo: nichts entfernt.") if self.demo else workspaces.worktree_remove(r["path"], wt)
            self.audit("workspace.worktree_remove", r["name"], ok=ok, path=wt, message=msg)
            if not ok:
                raise UserError(msg)
            return dict(self.workspaces_state(True), message=msg)
        raise UserError("Unbekannte Aktion.")

    # -- 0.46: Worktrees aufräumen, hier und auf den Agenten-Rechnern (Wunsch vom 25.11.)
    def _wt_locations(self):
        """Orte mit ihren Repos: dieser Rechner (Agenten mit «lokal», Checkouts für IntelliJ und Testen) und je SSH-Verbindung."""
        svc = self.agents
        locs = {"local": {"id": "local", "name": "Dieser Rechner", "conn": None, "repos": {}, "agents": []}}
        for a in (svc.agent_list() if svc else []):
            cid = a.get("connection") or "local"
            if cid not in locs:
                try:
                    conn = svc.conn_of(a)
                except Exception:                      # noqa: BLE001  Verbindung fehlt: der Agent fällt hier weg
                    continue
                locs[cid] = {"id": cid, "name": "%s (%s)" % (conn.get("name") or cid, conn.get("host") or "SSH"), "conn": conn, "repos": {}, "agents": []}
            locs[cid]["agents"].append(a.get("name") or a["id"])
            for p in svc.projects():
                try:
                    repo = svc.workdir(a, p["id"])
                except Exception:                      # noqa: BLE001
                    continue
                locs[cid]["repos"][repo] = svc._q(a, repo)
        for p in (self.cfg.get("projects") or []):
            path = self._repo_of("gitlab", p["id"])
            if path:
                locs["local"]["repos"].setdefault(path, path)
        for r in (self.ghc.get("repos") or []):
            path = self._repo_of("github", github.pid_of(r.get("id") or 0))
            if path:
                locs["local"]["repos"].setdefault(path, path)
        return [x for x in locs.values() if x["repos"] or x["id"] == "local"]

    def _wt_run(self, loc, script, timeout=90):
        if loc["conn"] is not None:
            return agent_ssh.run_remote(loc["conn"], script, timeout=timeout)
        shx = shutil.which("sh")
        if not shx:
            raise UserError("Dafür braucht tinyops «sh» (Windows: Git for Windows im PATH).")
        r = subprocess.run([shx, "-c", script], capture_output=True, timeout=timeout, stdin=subprocess.DEVNULL)
        return r.returncode, r.stdout.decode("utf-8", "replace"), r.stderr.decode("utf-8", "replace")

    def worktrees(self):
        """Alle Worktrees von tinyops je Ort, mit «kann weg» und Grund. Lesend; ein SSH-Aufruf je Agenten-Rechner, parallel."""
        if self.demo:
            return demo_worktrees()
        runs = {}
        if self.agents:
            for r in self.agents.store.agent_runs(limit=5000):
                runs[r["id"]] = r
        names = self.store.names()
        busy = wtclean.busy_of(runs.values())
        locs = self._wt_locations()
        unis = {u["name"]: u for u in self.store.uni_all()}
        open_cards = getattr(self, "_cards", None) or {}

        def one(loc):
            out = {"id": loc["id"], "name": loc["name"], "agents": loc["agents"], "repos": len(loc["repos"]), "error": "", "items": []}
            if not loc["repos"]:
                return out
            try:
                rc, so, se = self._wt_run(loc, wtclean.scan_script(list(loc["repos"].values()), quote=lambda x: x))
                rows, missing = wtclean.parse_scan(so)
                if rc and not rows:
                    out["error"] = (se or "Skript fehlgeschlagen").strip()[:300]
                elif rc:                               # 2026.51.7 (Review vom 18.12.): mittendrin abgebrochen, nicht alles eingelesen
                    out["error"] = ("Einlesen unvollständig (Exit %d): %s" % (rc, scrub((se or "").strip()) or "ohne Meldung"))[:300]
                if not out["error"] and not wtclean.scan_complete(so):    # 2026.51.7 (Review vom 19.12.): z. B. von SSH gekürzt
                    out["error"] = "Einlesen unvollständig: die Ausgabe kam nicht bis zum Ende an (%d Zeichen)" % len(so or "")
                bad = wtclean.scan_errors(so)
                if bad and not out["error"]:           # 2026.51.7 (Review vom 19.12.): ein Repo liess sich nicht einlesen, Exit trotzdem 0
                    out["error"] = ("Einlesen unvollständig: %d Repos ohne Worktree-Liste (%s)"
                                    % (len(bad), scrub("; ".join("%s: %s" % (r, m or "ohne Meldung") for r, m in bad[:3]))))[:300]
            except Exception as e:                     # noqa: BLE001  ein Ort ohne Verbindung hält die anderen nicht auf
                out["error"] = scrub(str(e))[:300]
                return out
            out["missing_repos"] = len(missing)
            for w in rows:
                kind, rid = wtclean.kind_of(w["path"])
                run = runs.get(rid) if rid else None
                ok, why = wtclean.verdict(w, run)
                if ok and wtclean.in_use(w, busy):      # Fortsetzung im Ordner des Vorgängers (Review vom 18.12.)
                    ok, why = False, "ein laufender Lauf arbeitet darin"
                w.update(kind=kind, run=rid, can=ok, why=why)
                if run:
                    w["run_status"], w["ticket"] = run["status"], run["ticket"]
                    w["name"] = names.get(run["ticket"]) or run["title"] or ""
                if kind == "universe":                 # 2026.50.2: gehört zu einem Universum; das räumt sich als Ganzes auf
                    u = unis.get(wtclean.universe_name(w["path"]))
                    w.update(can=False, why="über das Universum entfernen" if u else "Universum, das tinyops nicht (mehr) kennt", ticket=(u or {}).get("key") or "")
                w["closed"] = wtclean.ticket_closed(w.get("ticket"), open_cards)
                out["items"].append(w)
            out["items"].sort(key=lambda w: (not w["can"], -w["age_s"]))
            return out
        with ThreadPoolExecutor(max_workers=4) as ex:
            res = list(ex.map(one, locs))
        self._wt_seen = {(x["id"], w["path"]): (w["repo"], w["can"]) for x in res for w in x["items"]}
        return {"locations": res, "total": sum(len(x["items"]) for x in res), "can": sum(1 for x in res for w in x["items"] if w["can"])}

    WT_BATCH = 500

    def worktrees_clean(self, b):
        """Entfernt die gewählten (oder alle, die weg können) eines Orts. Geprüft wird beim Entfernen noch einmal, am Ort selbst."""
        loc_id = str(b.get("loc") or "")
        seen = getattr(self, "_wt_seen", None) or {}
        if self.demo:
            return {"removed": 0, "kept": [], "message": "Demo: nichts entfernt."}
        loc = next((x for x in self._wt_locations() if x["id"] == loc_id), None)
        if not loc:
            raise UserError("Diesen Ort kennt tinyops nicht (mehr). Einmal neu einlesen.")
        paths = [str(p) for p in (b.get("paths") or [])] if not b.get("all") else [p for (lid, p), (_, can) in seen.items() if lid == loc_id and can]
        items, over = [], paths[self.WT_BATCH:]       # 2026.51.7 (Review vom 19.12.): was über das Paket hinausgeht, ist unbestätigt
        for p in paths[:self.WT_BATCH]:
            hit = seen.get((loc_id, p))
            if not hit:
                raise UserError("«%s» kennt tinyops aus dem letzten Einlesen nicht. Einmal neu einlesen." % p)
            if wtclean.MARK not in p.replace("\\", "/"):
                raise UserError("Nur Worktrees unter .tinyops-wt räumt tinyops auf.")
            items.append((hit[0], p))
        if not items:
            return {"removed": 0, "kept": [], "message": "Nichts zum Aufräumen."}
        # 2026.51.7 (Review vom 19.12.): Entfernen und Start eines Laufs schliessen sich aus. Unter der Sperre von agents.start
        # die laufenden und zugewiesenen Läufe neu lesen; was eine Fortsetzung belegt, die seit dem Einlesen dazukam, bleibt.
        lock = self.agents.lock if self.agents else threading.RLock()
        with lock:
            busy = wtclean.busy_of(self.agents.store.agent_runs(limit=5000)) if self.agents else (set(), set())
            res = {p: {"ok": False, "fail": True, "msg": "ein laufender Lauf arbeitet darin"} for _, p in items if wtclean.in_use({"path": p}, busy)}
            todo = [(r, p) for r, p in items if p not in res]
            rc, so, se = self._wt_run(loc, wtclean.clean_script(todo), timeout=180) if todo else (0, "", "")
        res.update(wtclean.parse_clean(so))
        removed = [p for _, p in items if (res.get(p) or {}).get("ok")]
        kept = [{"path": p, "why": (res.get(p) or {}).get("msg") or (se or "keine Antwort").strip()[:200]} for _, p in items if p not in removed]
        # 2026.51.7 (Review vom 18.12.): nicht entfernt, obwohl es sollte (fail), oder ohne Antwort vom Ort (unbestätigt)
        failed = [p for _, p in items if p not in res or res[p].get("fail")] + over
        kept += [{"path": p, "why": "nicht bearbeitet (mehr als %d auf einmal)" % self.WT_BATCH} for p in over]
        for w in self.store.ide_all().values():        # IntelliJ- und Test-Worktrees: den Eintrag in tinyops mit entfernen
            if w["path"] in removed:
                self.store.ide_delete(w["ref"])
        self.audit("worktree.clean", loc_id, removed=len(removed), kept=len(kept))
        return {"removed": len(removed), "kept": kept, "failed": failed, "rc": rc,
                "message": "%d entfernt%s." % (len(removed), ", %d bleiben" % len(kept) if kept else "")}

    # -- 2026.50.2: Ticket abgeschlossen → Worktrees lokal und auf den Agenten-Rechnern und seine Universen aufräumen.
    # Die Regel steht in wtclean.closed_plan; hier nur Einlesen (lesend, je Ort ein Aufruf) und auf deinen Klick Entfernen.
    def closed_worktrees(self):
        if self.demo:
            return {"universes": [], "items": [], "kept": [], "demo": True}
        scan = self.worktrees()
        plan = wtclean.closed_plan(scan["locations"], self.store.uni_all(), getattr(self, "_cards", None) or {})
        return dict(plan, errors=[{"where": x["name"], "error": x["error"]} for x in scan["locations"] if x.get("error")])

    def closed_clean(self, b):
        """Entfernt, was closed_worktrees gezeigt hat: zuerst die Universen (Umsysteme stoppen, Aggregator-Worktree, eigene saubere
        Worktrees), dann je Ort die sauberen Worktrees. Geprüft wird am Ort noch einmal; Geändertes bleibt mit Grund."""
        if self.demo:
            return {"removed": 0, "universes": 0, "kept": [], "message": "Demo: nichts entfernt."}
        plan = self.closed_worktrees()
        only = set(str(k) for k in (b.get("keys") or []))
        pick = lambda key: not only or key in only               # noqa: E731
        kept, gone_u = [], 0
        for u in plan["universes"]:
            if not pick(u["key"]):
                continue
            try:
                r = self._uni_remove(self._uni_get(u["name"]), False)
                gone_u += 1
                kept += [{"path": p, "why": "geändert"} for p in r.get("kept") or []]
            except UserError as e:
                kept.append({"path": u["path"], "why": str(e)[:200]})
        removed = 0
        by_loc = {}
        for it in plan["items"]:
            if pick(it["ticket"]):
                by_loc.setdefault(it["loc"], []).append(it["path"])
        for loc, paths in by_loc.items():
            try:
                r = self.worktrees_clean({"loc": loc, "paths": paths})
                removed += r["removed"]
                kept += r["kept"]
            except UserError as e:
                kept += [{"path": p, "why": str(e)[:200]} for p in paths]
        self.audit("worktree.closed", ",".join(sorted(only)) or "alle", removed=removed, universes=gone_u, kept=len(kept))
        return {"removed": removed, "universes": gone_u, "kept": kept + [{"path": x["path"], "why": x["why"]} for x in plan["kept"] if pick(x["ticket"])],
                "message": "%d Worktrees und %d Universen entfernt%s." % (removed, gone_u, ", %d bleiben" % len(kept) if kept else "")}

    # -- 2026.51.7 (Endspurt A, E27): Branch-Karte je Aufgabe und Aufräumen beim Abschluss. Die Regeln stehen in branchmap;
    # hier nur Einlesen (Worktree-Scan, ein Aufruf je Ort), Läufe und Universen aus der Datenbank, Entfernen über worktrees_clean.
    BM_KV = "aufraeumen"

    def _bm_scan(self, fresh=False):
        """Worktree-Scan, eine Minute gemerkt: mehrere Karten hintereinander lesen git nicht jedes Mal an jedem Ort."""
        hit = getattr(self, "_bm_cache", None)
        if not fresh and hit and time.time() - hit[0] < 60:
            return hit[1]
        scan = self.worktrees()
        self._bm_cache = (time.time(), scan)
        return scan

    def _bm_state(self):
        try:
            return json.loads(self.store.kv_get(self.BM_KV) or "{}") or {}
        except ValueError:
            return {}

    def branch_map(self, task, fresh=False):
        """Branch-Karte einer Aufgabe, gegen git geprüft (lesend)."""
        task = str(task or "").strip()[:80]
        if not task:
            raise UserError("Welche Aufgabe? (task fehlt)")
        if self.demo:
            return branchmap.build(task, None, [], [], [])
        runs = self.agents.store.agent_runs(ticket=task) if self.agents else []
        names = {p["id"]: p.get("name") or "" for p in self.cfg.get("projects") or []}
        card = (getattr(self, "_cards", None) or {}).get(task)
        scan = self._bm_scan(fresh)
        return branchmap.build(task, card, runs, scan["locations"], self.store.uni_all(), names, self._bm_state().get(task))

    def cleanup_tick(self):
        """Vom Wächter (alle 10 min): Worktrees von Aufgaben, die auf «Fertig» stehen, einmal von selbst aufräumen.
        Nur saubere, deren Commit auf einem Branch liegt (am Ort noch einmal geprüft); Branches und Universen bleiben."""
        if self.demo:
            return []
        cards = getattr(self, "_cards", None) or {}
        state = branchmap.reopened(cards, self._bm_state())
        due = branchmap.cleanup_due(cards, state, time.time())
        if not due:
            self.store.kv_set(self.BM_KV, json.dumps(state, ensure_ascii=False))
            return []
        try:
            scan = self._bm_scan(fresh=True)
        except Exception as e:                         # noqa: BLE001  Einlesen ging nicht: jeder fällige Versuch zählt, nicht erledigt
            for key in due:
                state = branchmap.record(state, key, 0, [], [{"where": "Einlesen", "error": scrub(str(e))[:200]}], time.time())
            self.store.kv_set(self.BM_KV, json.dumps(state, ensure_ascii=False))
            return due
        errors = [{"where": x["name"], "error": x["error"]} for x in scan["locations"] if x.get("error")]
        plan = wtclean.closed_plan(scan["locations"], [], cards)
        for key in due:
            by_loc, removed, kept = {}, 0, [{"path": x["path"], "why": x["why"]} for x in plan["kept"] if x["ticket"] == key]
            busy_now = [k for k in kept if wtclean.transient(k["why"])]      # belegt ist nur für den Moment: Versuch bleibt offen
            kept = [k for k in kept if not wtclean.transient(k["why"])]
            for it in plan["items"]:
                if it["ticket"] == key:
                    by_loc.setdefault(it["loc"], []).append(it["path"])
            errs = list(errors) + ([{"where": "Läufe", "error": "%d Worktrees noch von laufenden Läufen belegt" % len(busy_now)}] if busy_now else [])
            batches = [(loc, paths[i:i + self.WT_BATCH]) for loc, paths in by_loc.items() for i in range(0, len(paths), self.WT_BATCH)]
            for loc, paths in batches:                 # in Paketen: worktrees_clean nimmt höchstens WT_BATCH Pfade (Review vom 19.12.)
                try:
                    r = self.worktrees_clean({"loc": loc, "paths": paths})
                    removed += r["removed"]
                    bad = set(r.get("failed") or [])
                    kept += [k for k in r["kept"] if k["path"] not in bad]
                    if bad:                                # fehlgeschlagen oder unbestätigt: Versuch nicht erledigt (Review vom 18.12.)
                        why = "; ".join(k["why"] for k in r["kept"] if k["path"] in bad)[:200] or "keine Antwort"
                        errs.append({"where": loc, "error": "%d nicht entfernt: %s" % (len(bad), why)})
                except Exception as e:                 # noqa: BLE001  auch SSH weg (AgentError): Versuch zählt, nicht erledigt (Review vom 18.12.)
                    errs.append({"where": loc, "error": scrub(str(e))[:200]})
            state = branchmap.record(state, key, removed, kept, errs, time.time())
            self.audit("worktree.auto", key, removed=removed, kept=len(kept), errors=len(errs))
            log.info("Aufräumen beim Abschluss %s: %d entfernt, %d bleiben%s", key, removed, len(kept), ", %d Orte nicht erreichbar" % len(errs) if errs else "")
        self.store.kv_set(self.BM_KV, json.dumps(state, ensure_ascii=False))
        self._bm_cache = None
        return due

    def _ws_repo_for(self, host, pid):
        """Ohne eingetragenen Pfad: den Checkout aus Workspaces nehmen, dessen Remote zum Projekt passt (0.34, «automatisch verbunden»).
        Nur ein echtes Repo, kein Worktree; bei mehreren das zuletzt geholte."""
        c = self.ws_cache or {}
        cand = [r for r in c.get("repos") or [] if r.get("ok") and (r.get("project") or {}).get("pid") == pid and (r.get("project") or {}).get("host") == host
                and Path(r["path"], ".git").is_dir()]
        if not cand:
            return ""
        cand.sort(key=lambda r: (r.get("fetched_days") is None, r.get("fetched_days") or 0))
        return cand[0]["path"]
