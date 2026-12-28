"""2026.53.2: Review nur mit den Änderungen, sichtbarer Stand beim Lauschen, Adressen mit Schnittstelle, Handy von aussen."""
import errno
import json
import logging
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
os.environ.setdefault("TINYOPS_HOME", tempfile.mkdtemp())
import devices  # noqa: E402
import listen  # noqa: E402
import test_access as ta  # noqa: E402


class Addresses(unittest.TestCase):
    def test_vpn_first_and_never_cut_off(self):
        rows = [("172.%d.0.1" % n, "br-%d" % n, "bridge") for n in range(17, 30)] + [("192.168.1.20", "enp3s0", ""), ("10.8.0.14", "wg0", "wireguard"), ("127.0.0.1", "lo", ""), ("x", "", "")]
        got = listen.interfaces(rows)
        self.assertEqual([(x["ip"], x["kind"]) for x in got[:2]], [("10.8.0.14", "vpn"), ("192.168.1.20", "lan")])
        self.assertEqual(len(got), 15, "nichts fällt weg")
        self.assertEqual(listen.reachable(got), ["10.8.0.14", "192.168.1.20"], "Docker-Netze nie im Link fürs Handy")
        self.assertEqual(listen.reachable(listen.interfaces(rows[:1])), ["172.17.0.1"])

    def test_kinds(self):
        for name, info, want in (("wg0", "", "vpn"), ("firma", "wireguard", "vpn"), ("tailscale0", "tun", "vpn"), ("docker0", "bridge", "virtual"), ("vmbr0", "bridge", "lan"), ("eth0", "", "lan"), ("", "", "lan")):
            self.assertEqual(listen.kind(name, info), want, name)
        self.assertEqual(listen.interfaces([("172.17.0.1", "", ""), ("172.20.5.9", "", "")])[0]["ip"], "172.20.5.9")

    def test_reads_ip_and_falls_back(self):
        out = json.dumps([{"ifname": "wg0", "linkinfo": {"info_kind": "wireguard"}, "addr_info": [{"local": "10.8.0.14"}]}, {"ifname": "lo", "addr_info": [{"local": "127.0.0.1"}]}])
        with mock.patch("subprocess.run", return_value=mock.Mock(returncode=0, stdout=out)):
            self.assertEqual(devices.lan_interfaces(), [{"ip": "10.8.0.14", "name": "wg0", "kind": "vpn"}])
        with mock.patch("subprocess.run", side_effect=OSError), mock.patch("socket.getaddrinfo", return_value=[(2, 1, 6, "", ("192.168.1.20", 0))]):
            self.assertEqual(devices.lan_addresses(), ["192.168.1.20"])


class Status(unittest.TestCase):
    def test_says_what_really_listens(self):
        st, jobs, fail, log = {}, [], [errno.EADDRNOTAVAIL, errno.EADDRNOTAVAIL], logging.getLogger("t5302")
        log.disabled = True

        def make(a):
            if a == "10.8.0.14" and fail:
                raise OSError(fail.pop(0), "x")
            return mock.Mock()
        listen.serve("127.0.0.1, 10.8.0.14", make, log, sleep=lambda s: None, spawn=jobs.append, status=st)
        self.assertEqual((st["127.0.0.1"]["state"], st["10.8.0.14"]["state"]), ("on", "wait"))
        self.assertTrue(st["10.8.0.14"]["why"])
        jobs[0]()
        self.assertEqual(st["10.8.0.14"], {"state": "on", "why": ""})
        fail[:] = [errno.EADDRNOTAVAIL, errno.EADDRINUSE]
        jobs.clear()
        listen.serve("127.0.0.1, 10.8.0.14", make, log, sleep=lambda s: None, spawn=jobs.append, status=st)
        jobs[0]()
        self.assertEqual(st["10.8.0.14"]["state"], "error")


class Remote(ta._Server):
    KEYED = True

    def test_overview_says_who_asks(self):
        self.assertFalse(json.loads(self.req("GET", "/api/overview")[2])["remote"])
        auth = self.pair()
        self.assertTrue(json.loads(self.req("GET", "/api/overview", dict(ta.OUTSIDE, **auth))[2])["remote"])

    def test_settings_show_the_state(self):
        d = json.loads(self.req("GET", "/api/settings")[2])["listen"]
        self.assertTrue({"status", "seen", "ifaces", "env", "wsl"} <= set(d))

    def test_link_uses_the_typed_address(self):
        import secretstore
        with mock.patch.object(secretstore, "set_secret", return_value={"access_token": "Test"}) as put:
            st, _, data = self.req("POST", "/api/settings/access_key", ta.XRW, {"only": "10.8.0.14"})
            self.assertEqual(st, 200, data)
            self.assertTrue(all(u.startswith("http://10.8.0.14:") for u in json.loads(data)["urls"]))
            put.reset_mock()
            self.assertEqual(self.req("POST", "/api/settings/access_key", ta.XRW, {"only": "wg0"})[0], 400)
            put.assert_not_called()

    def test_login_page_retries_once_and_then_asks(self):
        self.assertIn("sessionStorage", devices.login_page())
        self.assertNotIn("<script", devices.login_page(True))


if __name__ == "__main__":
    unittest.main()
