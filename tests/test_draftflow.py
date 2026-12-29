"""Slot 4 (2026.53.7): Ersetzen der GitLab-Entwürfe als eigener Ablauf.

`Contract` hält den bestehenden Vertrag von ReviewArea.review_drafts fest (vor dem Umbau gegen den alten Code geschrieben):
Reihenfolge der Aufrufe an GitLab und an den Store, Antwort, Schutz fremder und unmarkierter Entwürfe, Audit und den Ist-Stand
nach einem Teilfehler. `Flow` prüft draftflow.py ohne App, mit Ersatzclient und Ersatz-Store."""
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ.setdefault("TINYOPS_HOME", tempfile.mkdtemp())
import gitlab_review as gr  # noqa: E402
import server  # noqa: E402
from common import HttpStatus, UserError  # noqa: E402

DIFF = "@@ -10,4 +10,5 @@ class Foo\n ctx1\n-alt\n+neu1\n+neu2\n ctx2\n"
HEAD = "c0ffee12" + "0" * 32
OLD = "fedcba09" + "0" * 32
FINDINGS = [{"path": "src/Foo.java", "line": 12, "text": "neu1 prüft null nicht", "severity": "hoch"},
            {"path": "README.md", "line": 0, "text": "Doku fehlt", "severity": "mittel"}]


class FakeClient:
    """Ersatz für gitlab_review.Drafts: merkt sich jeden Aufruf in `log` (gemeinsam mit dem Store-Spion)."""
    log, gitlab, fail_create, versions_list, next_id = None, None, None, None, 600

    def __init__(self, *a):
        pass

    def versions(self, pid, iid):
        self.log.append(("gl.versions", pid, iid))
        return list(self.versions_list)

    def version(self, pid, iid, vid):
        self.log.append(("gl.version", pid, iid, vid))
        return {"id": vid, "base_commit_sha": "a" * 40, "start_commit_sha": "b" * 40,
                "head_commit_sha": next(v["head_commit_sha"] for v in self.versions_list if v["id"] == vid),
                "diffs": [{"old_path": "src/Foo.java", "new_path": "src/Foo.java", "diff": DIFF}]}

    def drafts(self, pid, iid):
        self.log.append(("gl.drafts", pid, iid))
        return [dict(d) for d in self.gitlab.values()]

    def delete(self, pid, iid, did):
        self.log.append(("gl.delete", pid, iid, did))
        self.gitlab.pop(did, None)

    def create(self, pid, iid, note, position=None):
        n = sum(1 for x in self.log if x[0] == "gl.create")
        self.log.append(("gl.create", pid, iid, "pos" if position else "allgemein"))
        if self.fail_create is not None and n == self.fail_create:
            raise self.fail_create_err
        type(self).next_id += 1
        did = type(self).next_id
        self.gitlab[did] = {"id": did, "note": note}
        return {"id": did}


def gitlab_with_drafts():
    m = gr.MARK
    return {500: {"id": 500, "note": "alt von tinyops\n\n" + m},           # vermerkt und markiert → wird ersetzt
            501: {"id": 501, "note": "von Hand bearbeitet, Marke weg"},      # vermerkt, ohne Marke → bleibt in GitLab
            502: {"id": 502, "note": "markiert, aber nicht vermerkt\n\n" + m},  # nicht vermerkt → bleibt
            503: {"id": 503, "note": "dein eigener Entwurf, von Hand"}}      # fremd → bleibt


class Contract(unittest.TestCase):
    def setUp(self):
        c = server.load_config(None)
        c.update(data_dir=tempfile.mkdtemp(), projects=[{"id": 1, "name": "demo"}], gitlab_url="http://gitlab.invalid")
        self.app = server.App(c, False, {}, Path("/nonexistent/c.json"), watchdog=False)
        self.app.cfg["gitlab_url"] = "http://gitlab.invalid"
        self.app._rv_token = lambda: "tok-abcdefgh"
        st = self.app.store
        self.rid = st.agent_run_add("a1", "1:feature-c", 1, "feature-c", "!9 Kollege C")
        st.agent_run_update(self.rid, status="fertig", phase="review", started=time.time() - 9, finished=time.time(),
                            mr=json.dumps({"host": "gitlab", "project_id": 1, "iid": 9, "sha": HEAD[:16], "target": "main", "url": "u/9"}),
                            findings=json.dumps(FINDINGS))
        for did in (500, 501, 504):                                  # 504: vermerkt, in GitLab schon weg
            st.draft_add(1, 9, did, self.rid, "alt")
        self.log = []
        self.gitlab = gitlab_with_drafts()
        attrs = dict(log=self.log, gitlab=self.gitlab, fail_create=None, versions_list=[{"id": 3, "head_commit_sha": HEAD}], next_id=600)
        self.Client = type("Client", (FakeClient,), attrs)
        p = mock.patch("gitlab_review.Drafts", self.Client)
        p.start()
        self.addCleanup(p.stop)
        for name in ("drafts_of", "draft_forget", "draft_add"):
            self.spy(st, name)
        self.spy(self.app.agents.store, "agent_run_update", "run.update")

    def spy(self, obj, name, label=None):
        real = getattr(obj, name)

        def wrapped(*a, **kw):
            self.log.append(((label or "store." + name),) + tuple(a))
            return real(*a, **kw)
        setattr(obj, name, wrapped)

    def audits(self):
        return [r for r in self.app.audit_log.export() if r["action"] == "review.drafts"]

    def mr(self):
        return json.loads(self.app.agents.store.agent_run(self.rid)["mr"])

    def test_order_answer_and_protection(self):
        out = self.app.review_drafts({"run": self.rid})
        steps = [x[0] for x in self.log]
        self.assertEqual(steps, ["gl.versions", "gl.version", "store.drafts_of", "gl.drafts", "gl.delete",
                                 "store.draft_forget", "store.draft_forget", "store.draft_forget",
                                 "gl.create", "store.draft_add", "gl.create", "store.draft_add", "run.update"])
        self.assertEqual([x[3] for x in self.log if x[0] == "gl.delete"], [500], "nur vermerkt UND markiert")
        self.assertEqual(sorted(x[3] for x in self.log if x[0] == "store.draft_forget"), [500, 501, 504])
        self.assertEqual(sorted(self.gitlab), [501, 502, 503, 601, 602], "fremde und unmarkierte Entwürfe bleiben in GitLab")
        self.assertEqual([d["draft_id"] for d in self.app.store.drafts_of(1, 9)], [601, 602])
        self.assertEqual({k: out[k] for k in ("created", "positioned", "general", "why", "replaced", "old", "url")},
                         {"created": 2, "positioned": 1, "general": 1, "why": {"nicht im Diff": 1}, "replaced": 1, "old": False, "url": "u/9"})
        self.assertEqual([(p["at"], p["how"], p["why"]) for p in out["placed"]],
                         [("src/Foo.java:12", "zeile", ""), ("README.md", "allgemein", "nicht im Diff")])
        self.assertEqual(self.mr()["placed"], out["placed"])
        self.assertNotIn("geprüft", self.gitlab[601]["note"] + self.gitlab[602]["note"])
        self.assertNotIn("reviewed at", self.gitlab[601]["note"])
        a = self.audits()
        self.assertEqual(len(a), 1)
        self.assertEqual(a[0]["target"], "1:feature-c")
        self.assertEqual(a[0]["detail"], {"run": self.rid, "mr": 9, "created": 2, "positioned": 1, "general": 1,
                                                      "replaced": 1, "why": {"nicht im Diff": 1}, "lang": "en"})

    def test_older_version_marks_note(self):
        self.Client.versions_list = [{"id": 3, "head_commit_sha": "9" * 40}, {"id": 2, "head_commit_sha": HEAD}]
        out = self.app.review_drafts({"run": self.rid})
        self.assertTrue(out["old"])
        self.assertIn(("gl.version", 1, 9, 2), self.log, "Position auf der Version, die geprüft wurde")
        self.assertIn("reviewed at c0ffee12", self.gitlab[601]["note"])

    def test_no_version(self):
        self.Client.versions_list = []
        with self.assertRaises(UserError) as e:
            self.app.review_drafts({"run": self.rid})
        self.assertIn("keine Diff-Version", str(e.exception))
        self.assertEqual([x[0] for x in self.log], ["gl.versions"])
        self.assertEqual(sorted(self.gitlab), [500, 501, 502, 503])
        self.assertEqual(self.audits(), [])

    def test_partial_failure_ist_stand(self):
        """Ist-Stand bei einem Teilfehler (AUD-05 entscheidet ein anderes Verfahren): die alten eigenen Entwürfe sind in GitLab gelöscht
        und lokal vergessen, der erste neue ist angelegt und vermerkt; die Liste in tinyops und das Audit bleiben aus."""
        self.Client.fail_create, self.Client.fail_create_err = 1, HttpStatus("GitLab: HTTP 500", 500)
        with self.assertRaises(HttpStatus):
            self.app.review_drafts({"run": self.rid})
        self.assertEqual(sorted(self.gitlab), [501, 502, 503, 601])
        self.assertEqual([d["draft_id"] for d in self.app.store.drafts_of(1, 9)], [601])
        self.assertNotIn("placed", self.mr())
        self.assertNotIn("run.update", [x[0] for x in self.log])
        self.assertEqual(self.audits(), [])

    def test_rejected_position_falls_back_to_general(self):
        self.Client.fail_create, self.Client.fail_create_err = 0, HttpStatus("GitLab: HTTP 422", 422)
        out = self.app.review_drafts({"run": self.rid})
        self.assertEqual((out["created"], out["positioned"], out["general"]), (2, 0, 2))
        self.assertEqual([x[3] for x in self.log if x[0] == "gl.create"], ["pos", "allgemein", "allgemein"])
        self.assertEqual(out["why"], {"von GitLab abgelehnt": 1, "nicht im Diff": 1})

    def test_demo_and_token_stop_before_gitlab(self):
        self.app._rv_token = lambda: ""
        with self.assertRaises(UserError):
            self.app.review_drafts({"run": self.rid})
        self.app._rv_token = lambda: "tok-abcdefgh"
        self.app.demo = True
        with self.assertRaises(UserError):
            self.app.review_drafts({"run": self.rid})
        self.assertEqual(self.log, [])


if __name__ == "__main__":
    unittest.main()
