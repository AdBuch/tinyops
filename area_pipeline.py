"""Roadmap und Wochenbericht (2026.49.4). Bereich von App; die Logik steht in pipeline.py, der Ablauf in docs/PIPELINE.md.

Roadmap: Punkte aus docs/roadmap.json, deine Reihenfolge, Notizen, «später» und eigene Wünsche in der Datenbank. Geht auch vom Handy.
Wochenbericht: einmal je Woche (Standard Freitag 18 Uhr, sonst beim nächsten Start) oder auf Klick: Roadmap, Prüfliste, Fehler aus dem Log,
Nutzung und Wünsche als Commit auf `bericht/<jahr>-<kw>` in dein privates Repo. Nur dorthin, nur wenn es privat ist, nur am Rechner
eingerichtet (Einstellungen). Das ist der einzige Ort, an den tinyops selbst pusht (Entscheid E19).
"""
import json
import shutil
import subprocess
import tempfile
import time

import apicalls
import pipeline
import qa
import secretstore
import tlog
from common import UserError
from httpclient import Http, HttpStatus
from secretstore import child_env, scrub

log = tlog.get("app")


class PipelineArea:
    USES = {"area_qa": ("ux_report", "qa_view")}

    def _rm_items(self):
        return pipeline.load_items(self.base / "docs" / "roadmap.json")

    def _rm_state(self):
        if self.demo:
            return getattr(self, "_rm_demo", {})
        try:
            return json.loads(self.store.kv_get("roadmap") or "{}")
        except ValueError:
            return {}

    # -- Roadmap
    def roadmap(self):
        lanes = pipeline.roadmap_view(self._rm_items(), self._rm_state())
        return {"lanes": lanes, "labels": pipeline.LANE_L, "next": {k: (pipeline.next_up(lanes, k) or {}).get("id") for k in pipeline.LANES},
                "feedback": self.feedback_status()}

    def roadmap_save(self, b):
        items = self._rm_items()
        st = pipeline.clean_state(b, [i["id"] for i in items])
        if self.demo:
            self._rm_demo = st                                       # Demo: nur im Speicher
        else:
            self.store.kv_set("roadmap", json.dumps(st, ensure_ascii=False))
        self.audit("roadmap.prio", "", lanes={k: len(v) for k, v in st["order"].items()}, notes=len(st["notes"]), later=len(st["later"]), wishes=len(st["wishes"]))
        return self.roadmap()

    # -- Wochenbericht
    def _fb_sent(self):
        try:
            return json.loads(self.store.kv_get("feedback.sent") or "{}")
        except ValueError:
            return {}

    def feedback_status(self):
        c = pipeline.cfg(self.cfg)
        due, at = pipeline.due_week(time.time(), c["weekday"], c["hour"])
        sent = self._fb_sent()
        try:
            has_token = bool(secretstore.resolve("feedback_token", (self.cfg.get("secrets") or {}).get("feedback_token"))[0])
        except secretstore.SecretError:
            has_token = False
        cur = pipeline.label(*pipeline.week_of(time.time()))
        return dict(c, token=has_token, due=due, now=cur, sent=sent.get(due), sent_now=sent.get(cur), last=sent.get("_last"), weekday_l=pipeline.WEEKDAYS[c["weekday"]],
                    branch=pipeline.BRANCH_PREFIX + due, git=bool(shutil.which("git")))

    def feedback_settings(self, b):
        """Einstellungen → Wochenbericht (nur am Rechner, routes.py sperrt /api/settings/ für andere Geräte)."""
        if self.demo:
            raise UserError("Im Demo-Modus werden keine Einstellungen gespeichert.")
        errors = {}
        new = pipeline.clean_cfg(b, errors)
        if errors:
            err = UserError("Einige Angaben sind ungültig: " + "; ".join(errors.values()))
            err.data = {"errors": errors}
            raise err
        tok = str(b.get("token") or "").strip()
        if tok:
            if any(ch.isspace() for ch in tok):
                raise UserError("Das Token enthält Leerzeichen (Kopierfehler?).")
            secretstore.set_secret("feedback_token", tok)
        import settings
        disk = {}
        if self.config_path.exists():
            with open(self.config_path, encoding="utf-8") as f:
                disk = json.load(f)
        if new["enabled"] and not (disk.get("feedback") or {}).get("enabled"):
            self.store.kv_set("feedback.since", str(time.time()))
        disk["feedback"] = new
        settings.write_config(self.config_path, disk)
        self.audit("feedback.settings", new["repo"], enabled=new["enabled"], weekday=new["weekday"], hour=new["hour"], token=bool(tok))
        self.reload()
        return self.feedback_status()

    def _fb_build(self, week):
        c = pipeline.cfg(self.cfg)
        inc = c["include"]
        lanes = pipeline.roadmap_view(self._rm_items(), self._rm_state()) if inc["roadmap"] else None
        qa_md, counts = "", None
        if inc["qa"]:
            secs = self.qa_view()["sections"]
            its = [i for s in secs for i in s["items"] if i["status"] != "auto"]
            counts = {k: sum(1 for i in its if i["status"] == v) for k, v in (("ok", "ok"), ("fail", "fehler"), ("skip", "übersprungen"), ("open", "offen"))}
            qa_md = qa.report_md(secs, self.version)
        usage = self.ux_report(7)["text"] if inc["usage"] else ""
        probs = None
        if inc["errors"]:
            try:
                probs = pipeline.log_problems(tlog.log_file(self.cfg).read_text(encoding="utf-8", errors="replace")[-2000000:], time.time() - 7 * 86400)
            except OSError:
                probs = []
        md, data = pipeline.build_report(week, self.version, time.time(), lanes, qa_md, counts, usage, probs)
        return scrub(md), json.loads(scrub(json.dumps(data, ensure_ascii=False)))

    def feedback_preview(self):
        week = pipeline.label(*pipeline.week_of(time.time()))
        md, data = self._fb_build(week)
        return {"week": week, "markdown": md, "json": data}

    def _fb_private(self, repo, token):
        """Nur in ein privates Repo: GitHub sagt es (GET /repos/<repo>, mit dem Token des Berichts)."""
        h = Http("Wochenbericht", "https://api.github.com", {"Authorization": "Bearer " + token, "Accept": "application/vnd.github+json",
                                                             "User-Agent": "tinyops"}, self.ssl_ctx)
        try:
            info = h.get("/repos/" + repo)
        except HttpStatus as e:
            raise UserError("GitHub kennt %s nicht oder das Token sieht es nicht (HTTP %s)." % (repo, e.code))
        if not info.get("private"):
            raise UserError("%s ist öffentlich. Der Wochenbericht geht nur in ein privates Repo (er kann interne Namen enthalten)." % repo)

    def feedback_send(self, week=None, auto=False):
        if self.demo:
            return {"ok": True, "demo": True, "branch": pipeline.BRANCH_PREFIX + (week or "2026-49")}
        c = pipeline.cfg(self.cfg)
        if not c["repo"]:
            raise UserError("Kein Repo eingetragen (Prüfen → Wochenbericht).")
        try:
            token = secretstore.resolve("feedback_token", (self.cfg.get("secrets") or {}).get("feedback_token"))[0]
        except secretstore.SecretError as e:
            raise UserError(str(e))
        if not token:
            raise UserError("Kein Token für den Wochenbericht eingetragen.")
        week = week or pipeline.label(*pipeline.week_of(time.time()))       # auf Klick: die laufende Woche
        self._fb_private(c["repo"], token)
        md, data = self._fb_build(week)

        def git(args, cwd, env):
            r = subprocess.run(["git"] + args, cwd=cwd, capture_output=True, text=True, timeout=120, stdin=subprocess.DEVNULL, env=child_env(**env))
            return r.returncode, r.stdout, scrub(r.stderr)
        rec = lambda m, what: apicalls.record("Wochenbericht", m, what)       # noqa: E731
        with tempfile.TemporaryDirectory(prefix="tinyops-bericht-") as td:
            try:
                br = pipeline.push(git, td, c["repo"], week, {"bericht.md": md, "bericht.json": json.dumps(data, ensure_ascii=False, indent=1) + "\n"}, token, rec)
            except (RuntimeError, ValueError) as e:
                self.audit("feedback.send", c["repo"], ok=False, week=week, auto=auto, error=str(e)[:200])
                raise UserError(str(e))
        sent = self._fb_sent()
        sent[week] = sent["_last"] = time.time()
        self.store.kv_set("feedback.sent", json.dumps({k: v for k, v in sent.items() if k == "_last" or k >= pipeline.label(*pipeline.week_of(time.time() - 120 * 86400))}))
        self.audit("feedback.send", c["repo"], ok=True, week=week, auto=auto, branch=br, bytes=len(md))
        if hasattr(self, "hub"):
            self.hub.publish("feedback")
        return {"ok": True, "branch": br, "repo": c["repo"], "week": week}

    def _feedback_tick(self, now=None):
        """Vom Wächter: ist die Woche fällig und noch nicht gesendet, einmal senden; nach einem Fehler frühestens in einer Stunde wieder."""
        c = pipeline.cfg(self.cfg)
        if self.demo or not c["enabled"] or not c["repo"]:
            return None
        now = now or time.time()
        week, at = pipeline.due_week(now, c["weekday"], c["hour"])
        since = float(self.store.kv_get("feedback.since") or 0)
        if self._fb_sent().get(week) or at < since or getattr(self, "_fb_retry", 0) > now:    # Wochen vor dem Einschalten nicht nachholen
            return None
        try:
            return self.feedback_send(week, auto=True)
        except Exception as e:                     # noqa: BLE001  der Wächter darf nicht sterben
            self._fb_retry = now + 3600
            log.warning("Wochenbericht %s nicht gesendet: %s", week, scrub(e))
            return None

