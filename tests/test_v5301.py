"""2026.53.1: Reiter «Reviews» (wie viele fremde MRs auf dein Review warten) und Lauschen auf einzelnen Adressen (VPN)."""
import errno
import http.client
import json
import logging
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import flow  # noqa: E402
import listen  # noqa: E402
import settings  # noqa: E402
import ui  # noqa: E402


def mr(iid, days=1, kind="review", **kw):
    return dict({"kind": kind, "title": "MR %d" % iid, "author": "kollege", "age_days": days, "url": "u", "project_id": 1, "iid": iid, "branch": "b%d" % iid,
                 "ref": "r%d" % iid}, **kw)


GL, GH = {"id": "gitlab", "name": "GitLab", "ok": True}, {"id": "github", "name": "GitHub", "ok": True}


class Panel(unittest.TestCase):
    def test_oldest_first_and_author_side_apart(self):
        p = flow.review_panel({"review": [mr(1, 0), mr(2, 5), mr(3, 9, my_review="approved"), mr(4, 7, draft=True)], "assigned": [mr(5, 3, "assigned")], "sources": [GL, GH]})
        self.assertEqual(p["open"], ["r2", "r5", "r1"])
        self.assertEqual(p["back"], ["r3", "r4"])
        self.assertEqual((p["oldest"], p["complete"]), (5, True))

    def test_never_your_own_and_each_once(self):
        p = flow.review_panel({"mine": [mr(1, kind="mr")], "review": [mr(1), mr(2)], "assigned": [mr(2, kind="assigned"), mr(1, kind="assigned", host="github", ref="g1")]})
        self.assertEqual(p["open"], ["r2", "g1"])         # gleiche Nummer auf GitHub ist ein anderer PR

    def test_unknown_is_not_zero(self):
        p = flow.review_panel({"sources": [GL, dict(GH, ok=False), {"id": "sonar", "name": "Sonar", "ok": False}]})
        self.assertEqual((p["open"], p["missing"], p["complete"]), ([], ["GitHub"], False))
        self.assertFalse(flow.review_panel({"loading": True})["complete"])
        self.assertTrue(flow.review_panel({"sources": [GL]})["complete"])


class Page(unittest.TestCase):
    def test_tab_and_parts(self):
        self.assertIn('data-view="reviews"', ui.page(ROOT))
        self.assertIn("reviews", ui.PARTS)
        self.assertIn("reviews", ui.CSS_PARTS)


class Srv:
    def __init__(self, a, log):
        self.a, self.log = a, log

    def serve_forever(self):
        self.log.append("läuft " + self.a)

    def server_close(self):
        self.log.append("zu " + self.a)


class Listen(unittest.TestCase):
    LOG = logging.getLogger("test-listen")

    def setUp(self):
        self.LOG.disabled = True

    def test_addresses(self):
        self.assertEqual(listen.addresses(""), ["127.0.0.1"])
        self.assertEqual(listen.addresses("127.0.0.1, 10.0.0.5,10.0.0.5"), ["127.0.0.1", "10.0.0.5"])
        self.assertEqual(listen.addresses("127.0.0.1,0.0.0.0"), ["0.0.0.0"])
        self.assertEqual([listen.network(x) for x in (None, "127.0.0.1", "127.0.0.1,10.0.0.5", "0.0.0.0")], [False, False, True, True])
        self.assertEqual(listen.only("127.0.0.1, 10.0.0.5"), ["10.0.0.5"])

    def test_typed_addresses(self):
        self.assertEqual(listen.with_home(["10.0.0.5"]), ("127.0.0.1, 10.0.0.5", ""))
        self.assertEqual(listen.with_home([]), ("0.0.0.0", ""))
        for bad in ("wg0", "10.0.0.5:8765", "127.0.0.1", "0.0.0.0", "::1"):
            self.assertTrue(listen.with_home([bad])[1], bad)

    def run_serve(self, bind, fail):
        """`fail`: Adresse → Liste von Fehlern, einer je Versuch."""
        log, jobs = [], []

        def make(a):
            if fail.get(a):
                raise OSError(fail[a].pop(0), "x")
            return Srv(a, log)
        srv = listen.serve(bind, make, self.LOG, sleep=lambda s: None, spawn=jobs.append)
        return srv, log, jobs

    def test_vpn_down_does_not_stop_the_start(self):
        srv, log, jobs = self.run_serve("10.0.0.5,127.0.0.1", {"10.0.0.5": [errno.EADDRNOTAVAIL] * 3})
        self.assertEqual((srv.a, log), ("127.0.0.1", []))
        jobs[0]()                                         # VPN kommt später
        self.assertEqual(log, ["läuft 10.0.0.5"])

    def test_port_in_use_stops_the_start(self):
        log = []

        def make(a):
            if a == "10.0.0.5":
                raise OSError(errno.EADDRINUSE, "x")
            return Srv(a, log)
        with self.assertRaises(OSError):
            listen.serve("127.0.0.1,10.0.0.5", make, self.LOG, spawn=lambda f: None)
        self.assertEqual(log, ["zu 127.0.0.1"])

    def test_settings(self):
        old = os.environ.get("TINYOPS_ACCESS_TOKEN")
        self.addCleanup(lambda: os.environ.pop("TINYOPS_ACCESS_TOKEN", None) if old is None else os.environ.__setitem__("TINYOPS_ACCESS_TOKEN", old))
        os.environ["TINYOPS_ACCESS_TOKEN"] = "k" * 32
        cfg, err = settings.build_config({}, {"access": {"network": True, "only": "10.0.0.5"}})
        self.assertEqual((err, cfg["bind"]), ({}, "127.0.0.1, 10.0.0.5"))
        v = settings.view(cfg, Path("/tmp/c.json"))["access"]
        self.assertEqual((v["network"], v["only"]), (True, ["10.0.0.5"]))
        self.assertEqual(settings.build_config(cfg, {"access": {"network": True, "only": ""}})[0]["bind"], "0.0.0.0")
        self.assertEqual(settings.build_config(cfg, {"access": {"network": True}})[0]["bind"], "127.0.0.1, 10.0.0.5")
        self.assertEqual(settings.build_config(cfg, {"access": {"network": False, "only": "10.0.0.5"}})[0]["bind"], "127.0.0.1")
        self.assertIn("access.only", settings.build_config({}, {"access": {"network": True, "only": "wg0"}})[1])


@unittest.skipUnless(sys.platform.startswith("linux"), "127.0.0.2 gibt es nur unter Linux von selbst")
class TwoAddresses(unittest.TestCase):
    """Echter Server auf 127.0.0.1 und 127.0.0.2 (steht für die VPN-Adresse): lokal frei, dort nur mit Schlüssel, sonst nirgends."""
    KEY = "test-schluessel-" + "y" * 20

    def start(self, key):
        d = Path(tempfile.mkdtemp())
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        (d / "config.json").write_text(json.dumps({"data_dir": str(d / "data"), "port": self.port, "bind": "127.0.0.1, 127.0.0.2"}))
        env = dict(os.environ, TINYOPS_NO_WATCHDOG="1", TINYOPS_HOME=str(d / "home"), TINYOPS_ACCESS_TOKEN=key)
        p = subprocess.Popen([sys.executable, str(ROOT / "server.py"), "--config", str(d / "config.json")], cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.addCleanup(lambda: (p.kill(), p.wait(5)))
        return p

    def get(self, ip, path):
        c = http.client.HTTPConnection(ip, self.port, timeout=10)
        c.request("GET", path, headers={"Host": "%s:%d" % (ip, self.port)})
        st = c.getresponse().status
        c.close()
        return st

    def test_local_free_vpn_with_key_nothing_else(self):
        self.start(self.KEY)
        for _ in range(100):
            try:
                self.get("127.0.0.2", "/healthz")
                break
            except OSError:
                time.sleep(0.2)
        self.assertEqual(self.get("127.0.0.1", "/api/settings"), 200)
        self.assertEqual(self.get("127.0.0.2", "/api/settings"), 401)
        self.assertEqual(self.get("127.0.0.2", "/?token=" + self.KEY), 302)
        with self.assertRaises(OSError):
            self.get("127.0.0.3", "/healthz")

    def test_without_key_it_does_not_start(self):
        self.assertNotEqual(self.start("").wait(20), 0)


if __name__ == "__main__":
    unittest.main()
