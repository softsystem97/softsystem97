"""Offline unit tests. No network or running Frappe required."""
import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from tools.ss97_mesh_presence import agent_status, pilot_node


def deny(*args):
    raise PermissionError


class Presence(unittest.TestCase):
    def setUp(self):
        self.cfg = dict(enabled=True, reporter="collector", session_id="s",
                        ticket="t", customer="c", binding="alias")
        self.session = types.SimpleNamespace(state="CLIENT_APPROVED", consented_at=1,
            technician="tech", client_user="client", customer="c", ticket_name="t")
        self.api = Mock()
        self.api._session.return_value = self.session
        self.api._expired.return_value = False
        self.api._authorized.return_value = "tech"
        self.f = types.SimpleNamespace(conf={"ss97_mesh_presence": self.cfg},
            session=types.SimpleNamespace(user="collector"), cache=Mock(),
            whitelist=lambda **kw: lambda fn: fn, throw=deny, PermissionError=PermissionError)
        pkg = types.ModuleType("offline_mesh")
        pkg.api = self.api
        path = Path(__file__).resolve().parents[1]/"softsystem97/remote/mesh_presence.py"
        spec = importlib.util.spec_from_file_location("offline_mesh.presence", path)
        self.m = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, {"frappe": self.f, "offline_mesh": pkg}):
            spec.loader.exec_module(self.m)
        self.m.time = Mock()
        self.m.time.time.return_value = 100

    def send(self):
        return self.m.report("s", "alias", "online", 99)

    def test_device(self):
        for conn, expected in [(1,"online"),(5,"online"),(2,"offline"),(0,"offline"),(None,"unknown")]:
            self.assertEqual(agent_status({"nodes":{"group":[{"_id":"node//a","conn":conn}]}},
                                         "node//a"), expected)

    def test_wrong_device(self):
        self.assertEqual(agent_status([{"_id":"node//b","conn":1}], "node//a"), "unknown")

    def test_duplicate(self):
        self.assertEqual(agent_status([{"_id":"node//a","conn":1}]*2, "node//a"), "unknown")

    def test_roundtrip(self):
        self.assertTrue(self.send()["received"])
        self.f.cache.get_value.return_value = self.f.cache.set_value.call_args.args[1]
        self.f.session.user = "tech"
        self.assertEqual(self.m.presence("s"), dict(agent_status="online", observed_at=99))
        self.api._authorized.assert_called_once_with(self.session, "technician")
        self.m.time.time.return_value = 159
        self.assertEqual(self.m.presence("s"), dict(agent_status="unknown"))

    def test_wrong_actor(self):
        self.f.session.user = "tech"
        self.assertRaises(PermissionError, self.send)

    def test_disabled(self):
        self.cfg["enabled"] = False
        self.assertRaises(PermissionError, self.send)

    def test_consent(self):
        self.session.state = "CLIENT_READY"
        self.assertRaises(PermissionError, self.send)

    def test_expired(self):
        self.api._expired.return_value = True
        self.assertRaises(PermissionError, self.send)

    def test_customer(self):
        self.cfg["customer"] = "other"
        self.assertRaises(PermissionError, self.send)

    def test_revoked(self):
        self.api._revalidate_remote_technician.side_effect = PermissionError
        self.assertRaises(PermissionError, self.m.presence, "s")
        self.f.cache.get_value.assert_not_called()

    def test_stale(self):
        self.assertRaises(PermissionError, self.m.report, "s", "alias", "online", 70)


class PilotUrl(unittest.TestCase):
    key = "aB@$" * 16
    page = "https://ss97.test:8443/?viewmode=10&gotonode=" + key

    def test_device_page(self):
        for url in (self.page, self.page.replace("@", "%40").replace("$", "%24")):
            self.assertEqual(pilot_node({"SS97_DEVICE_URL":url}), "node//" + self.key)

    def test_wrong_origin(self):
        for url in (self.page.replace("https:", "http:"), self.page.replace("test:", "test.evil:")):
            self.assertRaises(ValueError, pilot_node, {"SS97_DEVICE_URL":url})

    def test_bad_id(self):
        for url in (self.page[:-1], self.page + "&gotonode=x", self.page + "#test"):
            self.assertRaises(ValueError, pilot_node, {"SS97_DEVICE_URL":url})

    def test_fixed_binding(self):
        self.assertRaises(ValueError, pilot_node, {"SS97_DEVICE_URL": self.page, "SS97_NODE":"node//other"})
        self.assertEqual(pilot_node({"SS97_NODE":"node//other"}), "node//other")
