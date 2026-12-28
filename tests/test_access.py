"""Slot 1 (2026.50.1): HTTP-Zugriffsentscheidungen als Verträge.

Ein echter Server im Prozess, Anfragen über HTTP. Die Herkunft wird wie im Betrieb unterschieden: dieser Rechner
(Host 127.0.0.1, keine Proxy-Header), ein gekoppeltes Gerät (Cookie oder «Authorization: Bearer»), eine Sitzung mit
Zugangsschlüssel von aussen und eine Anfrage von aussen ohne Anmeldung. «Von aussen» heisst wie bei einem Proxy auf
diesem Rechner: ein Proxy-Header (X-Forwarded-For) oder ein anderer erlaubter Host-Name.

Die Tests halten die Statuscodes, Meldungen und Antwortheader fest, die vor dem Umbau galten (Abnahme Slot 1).
Die Soll-Policy für AUD-01 bleibt eine eigene Entscheidung; hier steht nur, was heute gilt.
"""
import hashlib
import http.client
import json
import os
import sys
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("TINYOPS_HOME", tempfile.mkdtemp())
import server  # noqa: E402

KEY = "test-schluessel-" + "k" * 24
SESSION = hashlib.sha256(("tinyops-session:" + KEY).encode("utf-8")).hexdigest()
OUTSIDE = {"X-Forwarded-For": "192.168.1.50"}          # wie Tailscale serve oder Caddy auf diesem Rechner
XRW = {"X-Requested-With": "tinyops", "Content-Type": "application/json"}
NOT_PAIRED = "Dieses Gerät ist nicht gekoppelt. Am Rechner: Einstellungen → App und Handy."
NO_KEY = "Zugriffstoken fehlt: Seite einmal mit ?token=... öffnen."
NO_XRW = "Header X-Requested-With fehlt."
MACHINE = "Einstellungen ändern und Aktionen am Rechner gehen nur am Rechner selbst, nicht von einem anderen Gerät (gekoppelt oder mit Zugangsschlüssel)."
PAIR_LOCAL = "Geräte koppeln und entfernen geht nur am Rechner selbst."
BAD_HOST = "Host nicht erlaubt (allowed_hosts in der config.json)."
# Schreibaktionen, die nur am Rechner gehen (Auswahl aus jeder Gruppe der Sperrliste in routes.py)
MACHINE_POSTS = ("/api/settings/save", "/api/settings/access_key", "/api/m365/login", "/api/update/run", "/api/update/service",
                 "/api/test/start", "/api/voice/kit", "/api/worktrees/clean", "/api/prompts/template", "/api/branch/new",
                 "/api/universes/variants", "/api/feedback/send")


class _Server(unittest.TestCase):
    KEYED = False

    @classmethod
    def setUpClass(cls):
        c = server.load_config(None)
        c.update(data_dir=tempfile.mkdtemp(), allowed_hosts=["rechner.local"])
        cls.app = server.App(c, False, {"access_token": KEY} if cls.KEYED else {}, Path("/nonexistent/c.json"), watchdog=False)
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), server.make_handler(cls.app))
        cls.srv.daemon_threads = True
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.port = cls.srv.server_address[1]

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()

    def setUp(self):
        self.app.devices.claims, self.app.devices.codes = [], {}       # Bremse gegen Durchprobieren gilt je Minute für alle Tests

    def req(self, method, path, headers=None, body=None, host=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=15)
        h = {"Host": host or "127.0.0.1:%d" % self.port}
        h.update(headers or {})
        c.request(method, path, body=json.dumps(body).encode() if body is not None else None, headers=h)
        r = c.getresponse()
        data = r.read()
        out = (r.status, {k.lower(): v for k, v in r.getheaders()}, data)
        c.close()
        return out

    def error(self, data):
        return json.loads(data)["error"]

    def pair(self, mode="cookie"):
        """Ein Gerät koppeln, wie es das Handy tut: Code am Rechner, Einlösen von aussen."""
        st, _, data = self.req("POST", "/api/pair/start", XRW, {})
        self.assertEqual(st, 200, data)
        code = json.loads(data)["code"]
        st, hdr, data = self.req("POST", "/api/pair/claim", dict(XRW, **OUTSIDE), {"code": code, "name": "Handy", "mode": mode})
        self.assertEqual(st, 200, data)
        if mode == "token":
            return {"Authorization": "Bearer " + json.loads(data)["token"]}
        return {"Cookie": hdr["set-cookie"].split(";")[0]}

    def assertDenied(self, out, code, msg):
        st, hdr, data = out
        self.assertEqual(st, code, data)
        self.assertEqual(self.error(data), msg)
        self.assertEqual(hdr["content-type"], "application/json; charset=utf-8")
        self.assertEqual(hdr["cache-control"], "no-store")
        self.assertEqual(hdr["x-content-type-options"], "nosniff")


class WithoutKey(_Server):
    """Ohne Zugangsschlüssel: dieser Rechner frei, von aussen nur gekoppelte Geräte."""

    # -- Healthcheck
    def test_healthz_from_anywhere(self):
        for h, host in (({}, None), (OUTSIDE, None), ({}, "boese.example")):
            st, hdr, data = self.req("GET", "/healthz", h, host=host)
            self.assertEqual(st, 200, (h, host))
            self.assertEqual(json.loads(data), {"ok": True, "version": server.VERSION})
            self.assertEqual(hdr["cache-control"], "no-store")

    def test_healthz_only_get(self):
        st, _, data = self.req("POST", "/healthz", dict(XRW, **OUTSIDE), {})
        self.assertEqual(st, 401, "kein Sonderweg ausser GET")

    # -- Host-Header (DNS-Rebinding)
    def test_unknown_host_is_refused_before_anything_else(self):
        for path in ("/", "/api/overview", "/manifest.webmanifest", "/api/pair/claim"):
            self.assertDenied(self.req("GET", path, host="boese.example"), 403, BAD_HOST)

    # -- dieser Rechner
    def test_local_session_reads_and_acts(self):
        st, hdr, body = self.req("GET", "/")
        self.assertEqual(st, 200)
        self.assertEqual(hdr["content-type"], "text/html; charset=utf-8")
        self.assertEqual(hdr["referrer-policy"], "no-referrer")
        self.assertIn("default-src 'self'", hdr["content-security-policy"])
        self.assertEqual(self.req("GET", "/api/settings")[0], 200)
        self.assertEqual(self.req("GET", "/api/pair/devices")[0], 200)
        # nur Aktionen, die an ungültigen Angaben scheitern: der Test soll am Rechner nichts auslösen
        for path, body, want in (("/api/settings/gibt-es-nicht", {}, 404), ("/api/prompts/template", {"name": "gibt-es-nicht", "text": "x"}, 400)):
            st, _, data = self.req("POST", path, XRW, body)
            self.assertEqual(st, want, "%s am Rechner: bis zur Funktion (%s)" % (path, data[:200]))

    def test_local_writes_need_custom_header(self):
        for method, path in (("POST", "/api/settings/save"), ("POST", "/api/pair/start"), ("PATCH", "/api/ideas/1"),
                             ("DELETE", "/api/ideas/1"), ("POST", "/api/roadmap/answer")):
            self.assertDenied(self.req(method, path, {"Content-Type": "application/json"}, {}), 403, NO_XRW)

    # -- von aussen ohne Anmeldung
    def test_outside_without_device(self):
        st, hdr, body = self.req("GET", "/", OUTSIDE)
        self.assertEqual(st, 401)
        self.assertEqual(hdr["content-type"], "text/html; charset=utf-8")
        self.assertIn(b"/pair", body)
        for method, path in (("GET", "/api/overview"), ("GET", "/api/settings"), ("GET", "/api/events"), ("POST", "/api/settings/save"),
                             ("POST", "/api/pair/start"), ("GET", "/api/pair/devices"), ("POST", "/api/pair/revoke")):
            self.assertDenied(self.req(method, path, dict(XRW, **OUTSIDE), {} if method == "POST" else None), 401, NOT_PAIRED)

    def test_outside_by_host_name_counts_as_outside(self):
        self.assertDenied(self.req("GET", "/api/overview", host="rechner.local:%d" % self.port), 401, NOT_PAIRED)

    def test_outside_token_param_does_nothing_without_key(self):
        self.assertDenied(self.req("GET", "/api/overview?token=" + KEY, OUTSIDE), 401, NOT_PAIRED)

    def test_public_shell_needs_no_login(self):
        st, hdr, _ = self.req("GET", "/manifest.webmanifest", OUTSIDE)
        self.assertEqual((st, hdr["content-type"]), (200, "application/manifest+json; charset=utf-8"))
        st, hdr, _ = self.req("GET", "/sw.js", OUTSIDE)
        self.assertEqual((st, hdr["content-type"]), (200, "text/javascript; charset=utf-8"))
        st, hdr, _ = self.req("GET", "/icon.svg", OUTSIDE)
        self.assertEqual((st, hdr["content-type"], hdr["cache-control"]), (200, "image/svg+xml", "max-age=86400"))
        st, hdr, body = self.req("GET", "/pair", OUTSIDE)
        self.assertEqual((st, hdr["content-type"]), (200, "text/html; charset=utf-8"))

    def test_public_list_is_get_only(self):
        self.assertDenied(self.req("POST", "/pair", dict(XRW, **OUTSIDE), {}), 401, NOT_PAIRED)

    # -- Koppeln
    def test_claim_needs_custom_header(self):
        self.assertDenied(self.req("POST", "/api/pair/claim", dict(OUTSIDE, **{"Content-Type": "application/json"}), {"code": "X"}), 403, NO_XRW)

    def test_claim_with_wrong_code(self):
        st, _, data = self.req("POST", "/api/pair/claim", dict(XRW, **OUTSIDE), {"code": "AAAA-AAAA"})
        self.assertEqual(st, 400)
        self.assertIn("Code", self.error(data))

    def test_claim_sets_device_cookie(self):
        st, _, data = self.req("POST", "/api/pair/start", XRW, {})
        code = json.loads(data)["code"]
        st, hdr, data = self.req("POST", "/api/pair/claim", dict(XRW, **OUTSIDE), {"code": code, "name": "Handy"})
        self.assertEqual(st, 200)
        self.assertEqual(json.loads(data), {"ok": True, "device": "Handy"})
        ck = hdr["set-cookie"]
        self.assertTrue(ck.startswith("tinyops_dev="), ck)
        self.assertIn("HttpOnly", ck)

    def test_claim_token_mode_returns_token(self):
        st, _, data = self.req("POST", "/api/pair/start", XRW, {})
        code = json.loads(data)["code"]
        st, hdr, data = self.req("POST", "/api/pair/claim", dict(XRW, **OUTSIDE), {"code": code, "name": "App", "mode": "token"})
        d = json.loads(data)
        self.assertEqual((st, d["ok"], d["version"]), (200, True, server.VERSION))
        self.assertTrue(d["token"])
        self.assertNotIn("set-cookie", hdr)

    # -- gekoppeltes Gerät
    def test_paired_device_reads(self):
        for mode in ("cookie", "token"):
            auth = self.pair(mode)
            for path in ("/", "/api/overview", "/api/settings"):
                st, _, data = self.req("GET", path, dict(OUTSIDE, **auth))
                self.assertEqual(st, 200, (mode, path, data[:200]))

    def test_paired_device_may_answer_questions(self):
        auth = self.pair()
        st, _, data = self.req("POST", "/api/roadmap/answer", dict(XRW, **OUTSIDE, **auth), {"id": "gibt-es-nicht", "text": "x"})
        self.assertEqual(st, 400, "kommt bis zur Funktion (keine Sperre)")
        self.assertIn("Frage", self.error(data))

    def test_paired_device_has_no_machine_actions(self):
        auth = self.pair()
        for path in MACHINE_POSTS:
            self.assertDenied(self.req("POST", path, dict(XRW, **OUTSIDE, **auth), {}), 403, MACHINE)
        self.assertDenied(self.req("PATCH", "/api/settings/save", dict(XRW, **OUTSIDE, **auth), {}), 403, MACHINE)

    def test_paired_device_does_not_pair_or_revoke(self):
        auth = self.pair("token")
        for method, path in (("GET", "/api/pair/devices"), ("POST", "/api/pair/start"), ("POST", "/api/pair/revoke")):
            self.assertDenied(self.req(method, path, dict(XRW, **OUTSIDE, **auth), {} if method == "POST" else None), 403, PAIR_LOCAL)

    def test_paired_device_on_this_machine_is_still_a_device(self):
        """Ein Geräte-Cookie im Browser am Rechner: es gelten die Grenzen des Geräts."""
        auth = self.pair()
        self.assertDenied(self.req("POST", "/api/settings/save", dict(XRW, **auth), {}), 403, MACHINE)
        self.assertDenied(self.req("GET", "/api/pair/devices", auth), 403, PAIR_LOCAL)

    def test_paired_device_writes_need_custom_header(self):
        auth = self.pair()
        self.assertDenied(self.req("POST", "/api/roadmap/answer", dict(OUTSIDE, **auth), {}), 403, NO_XRW)

    # -- Gerät entfernen
    def test_revoke_ends_device_access(self):
        auth = self.pair()
        self.assertEqual(self.req("GET", "/api/overview", dict(OUTSIDE, **auth))[0], 200)
        did = max(d["id"] for d in self.app.devices.list())
        st, _, data = self.req("POST", "/api/pair/revoke", XRW, {"id": did})
        self.assertEqual(st, 200, data)
        self.assertIn("devices", json.loads(data))
        self.assertDenied(self.req("GET", "/api/overview", dict(OUTSIDE, **auth)), 401, NOT_PAIRED)

    def test_revoke_unknown_device(self):
        st, _, data = self.req("POST", "/api/pair/revoke", XRW, {"id": 999999})
        self.assertEqual(st, 400)

    # -- CORS-Vorabfrage
    def test_options_without_app_origin(self):
        st, hdr, _ = self.req("OPTIONS", "/api/overview", {"Origin": "https://fremd.example"})
        self.assertEqual(st, 403)
        self.assertNotIn("access-control-allow-origin", hdr)


class WithKey(_Server):
    """Mit Zugangsschlüssel: dieser Rechner frei, von aussen Schlüssel oder gekoppeltes Gerät; beide ohne Rechner-Aktionen (AUD-01)."""
    KEYED = True

    def key_cookie(self):
        st, hdr, _ = self.req("GET", "/?token=" + KEY, OUTSIDE)
        self.assertEqual(st, 302)
        return {"Cookie": hdr["set-cookie"].split(";")[0]}

    def test_this_machine_needs_no_key(self):
        self.assertEqual(self.req("GET", "/api/settings")[0], 200)
        st, _, data = self.req("POST", "/api/pair/start", XRW, {})
        self.assertEqual(st, 200, data)

    def test_outside_without_key(self):
        for method, path in (("GET", "/api/overview"), ("POST", "/api/settings/save"), ("GET", "/api/pair/devices")):
            self.assertDenied(self.req(method, path, dict(XRW, **OUTSIDE), {} if method == "POST" else None), 401, NO_KEY)
        st, hdr, body = self.req("GET", "/", OUTSIDE)                 # 2026.53.2: Anmeldeseite statt roher Meldung, verrät keine Daten
        self.assertEqual((st, hdr["content-type"], hdr["cache-control"]), (401, "text/html; charset=utf-8", "no-store"))
        self.assertIn(b'name="token"', body)
        self.assertIn(b"/pair", body)

    def test_wrong_key(self):
        st, _, body = self.req("GET", "/?token=falsch<b>", OUTSIDE)
        self.assertEqual(st, 401)
        self.assertIn("gilt nicht", body.decode())
        self.assertNotIn(b"falsch", body, "die Eingabe steht nie in der Antwort")
        self.assertDenied(self.req("GET", "/api/overview?token=falsch", OUTSIDE), 401, NO_KEY)
        self.assertDenied(self.req("GET", "/api/overview", dict(OUTSIDE, Cookie="tinyops=" + "0" * 64)), 401, NO_KEY)

    def test_key_is_swapped_for_a_cookie(self):
        st, hdr, body = self.req("GET", "/api/overview?token=" + KEY, OUTSIDE)
        self.assertEqual((st, body), (302, b""))
        self.assertEqual(hdr["location"], "/")
        self.assertEqual(hdr["set-cookie"], "tinyops=%s; HttpOnly; SameSite=Strict; Path=/" % SESSION)
        self.assertEqual(hdr["content-length"], "0")

    def test_key_session_reads(self):
        ck = self.key_cookie()
        for path in ("/", "/api/overview", "/api/settings"):
            self.assertEqual(self.req("GET", path, dict(OUTSIDE, **ck))[0], 200, path)

    def test_key_session_has_no_machine_actions(self):
        ck = self.key_cookie()
        for path in MACHINE_POSTS:
            self.assertDenied(self.req("POST", path, dict(XRW, **OUTSIDE, **ck), {}), 403, MACHINE)
        for method, path in (("GET", "/api/pair/devices"), ("POST", "/api/pair/start"), ("POST", "/api/pair/revoke")):
            self.assertDenied(self.req(method, path, dict(XRW, **OUTSIDE, **ck), {} if method == "POST" else None), 403, PAIR_LOCAL)

    def test_key_session_writes_need_custom_header(self):
        ck = self.key_cookie()
        self.assertDenied(self.req("POST", "/api/roadmap/answer", dict(OUTSIDE, **ck), {}), 403, NO_XRW)
        st, _, _ = self.req("POST", "/api/roadmap/answer", dict(XRW, **OUTSIDE, **ck), {"id": "gibt-es-nicht"})
        self.assertEqual(st, 400, "kommt bis zur Funktion")

    def test_paired_device_needs_no_key(self):
        auth = self.pair("token")
        self.assertEqual(self.req("GET", "/api/overview", dict(OUTSIDE, **auth))[0], 200)
        self.assertDenied(self.req("POST", "/api/settings/save", dict(XRW, **OUTSIDE, **auth), {}), 403, MACHINE)

    def test_public_shell_and_claim_need_no_key(self):
        self.assertEqual(self.req("GET", "/manifest.webmanifest", OUTSIDE)[0], 200)
        st, _, _ = self.req("POST", "/api/pair/claim", dict(XRW, **OUTSIDE), {"code": "AAAA-AAAA"})
        self.assertEqual(st, 400, "bis zum Einlösen, ohne Schlüssel")

    def test_healthz_needs_no_key(self):
        self.assertEqual(self.req("GET", "/healthz", OUTSIDE)[0], 200)


class Decide(unittest.TestCase):
    """decide() und machine_only() ohne Server: dieselben Fälle, schnell und einzeln prüfbar."""
    ALLOWED = {"localhost", "127.0.0.1", "[::1]", "rechner.local"}

    def run_decide(self, method="GET", path="/api/overview", query="", headers=None, ip="127.0.0.1", token="", dev=None):
        import routes
        calls = []

        def check(cookie, auth):
            calls.append((cookie, auth))
            return dev
        h = {"Host": "127.0.0.1:8765"}
        h.update(headers or {})
        acc = routes.decide(method, path, query, h, ip, self.ALLOWED, token, SESSION if token else "", check)
        return acc, calls

    def test_host(self):
        acc, calls = self.run_decide(headers={"Host": "boese.example"})
        self.assertEqual(acc.deny[:2], (403, BAD_HOST))
        self.assertEqual(calls, [], "kein Gerät nachgeschlagen")
        self.assertEqual(acc.log[1:], ("boese.example", "127.0.0.1"))
        self.assertTrue(self.run_decide(headers={"Host": "[::1]:8765"})[0].ok)

    def test_local(self):
        acc, _ = self.run_decide()
        self.assertTrue(acc.ok)
        self.assertFalse(acc.other_device)
        self.assertEqual(self.run_decide("POST")[0].deny[:2], (403, NO_XRW))
        self.assertTrue(self.run_decide("POST", headers={"X-Requested-With": "tinyops"})[0].ok)
        self.assertTrue(self.run_decide(token=KEY)[0].ok, "der Schlüssel gilt nur von aussen")

    def test_outside(self):
        for h, ip in ((OUTSIDE, "127.0.0.1"), ({"Host": "rechner.local"}, "127.0.0.1"), ({}, "192.168.1.50")):
            acc, _ = self.run_decide(headers=h, ip=ip)
            self.assertEqual(acc.deny, (401, NOT_PAIRED, False), (h, ip))
            self.assertTrue(acc.remote)
        self.assertEqual(self.run_decide(path="/", headers=OUTSIDE)[0].deny, (401, NOT_PAIRED, True), "Seite statt JSON")

    def test_public(self):
        acc, calls = self.run_decide(path="/sw.js", headers=OUTSIDE)
        self.assertTrue(acc.ok and acc.public and acc.remote)
        self.assertEqual(calls, [])
        self.assertEqual(self.run_decide("POST", "/api/pair/claim", headers=OUTSIDE)[0].deny[:2], (403, NO_XRW))
        acc, _ = self.run_decide("POST", "/api/pair/claim", headers=dict(OUTSIDE, **XRW), token=KEY)
        self.assertTrue(acc.ok and acc.public)

    def test_device(self):
        dev = {"id": 1, "name": "Handy"}
        acc, calls = self.run_decide(headers=dict(OUTSIDE, Cookie="tinyops_dev=1.x", Authorization="Bearer y"), dev=dev, token=KEY)
        self.assertTrue(acc.ok)
        self.assertIs(acc.dev, dev)
        self.assertTrue(acc.other_device)
        self.assertEqual(calls, [("tinyops_dev=1.x", "Bearer y")])
        self.assertTrue(self.run_decide(dev=dev)[0].other_device, "auch am Rechner bleibt ein Gerät ein Gerät")

    def test_key(self):
        acc, _ = self.run_decide(headers=OUTSIDE, token=KEY)
        self.assertEqual(acc.deny[:2], (401, NO_KEY))
        acc, _ = self.run_decide(query="token=" + KEY, headers=OUTSIDE, token=KEY)
        self.assertEqual((acc.redirect, acc.deny, acc.ok), (SESSION, None, False))
        self.assertEqual(self.run_decide(query="token=x", headers=OUTSIDE, token=KEY)[0].deny[:2], (401, NO_KEY))
        acc, _ = self.run_decide(headers=dict(OUTSIDE, Cookie="a=b; tinyops=" + SESSION), token=KEY)
        self.assertTrue(acc.ok)
        self.assertTrue(acc.other_device, "Sitzung mit Schlüssel von aussen hat die Grenzen eines Geräts (AUD-01)")
        acc, _ = self.run_decide("POST", headers=dict(OUTSIDE, Cookie="tinyops=" + SESSION), token=KEY)
        self.assertEqual(acc.deny[:2], (403, NO_XRW))

    def test_machine_only(self):
        import routes
        for path in MACHINE_POSTS + ("/api/settings", "/api/m365/x", "/api/universes/x/remove"):
            self.assertTrue(routes.machine_only("POST", path), path)
            self.assertTrue(routes.machine_only("DELETE", path), path)
            self.assertFalse(routes.machine_only("GET", path), path)
        for path in ("/api/roadmap/answer", "/api/roadmap/prio", "/api/ideas", "/api/pair/claim", "/api/universes", "/api/branchx"):
            self.assertFalse(routes.machine_only("POST", path), path)

    def test_allowed_hosts(self):
        import routes
        self.assertEqual(routes.allowed_hosts(["Rechner.Local"], "", ""), {"localhost", "127.0.0.1", "[::1]", "rechner.local"})
        self.assertIn("handy.ts.net", routes.allowed_hosts([], "handy.ts.net", ""))
        self.assertTrue({"192.168.1.9", "[192.168.1.9]"} <= routes.allowed_hosts([], "", "192.168.1.9"))
        self.assertEqual(routes.allowed_hosts([], "", "0.0.0.0"), {"localhost", "127.0.0.1", "[::1]"})


if __name__ == "__main__":
    unittest.main()
