"""Run with python -m unittest tools.test_mesh_ticket."""
import importlib.util
import sys
import unittest
from pathlib import Path
from types import ModuleType, SimpleNamespace as NS
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1] / "softsystem97"


def load(name, file):
    spec = importlib.util.spec_from_file_location(name, ROOT / file)
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


def deny(*args):
    raise PermissionError


class Handoff(unittest.TestCase):
    def setUp(self):
        self.cfg = dict(enabled=True, console_enabled=True, session_id="s",
                        ticket="t", customer="c", binding="b", reporter="collector")
        self.ticket = NS(name="t", customer="c", raised_by="owner", status="Open",
                         ss97_required_track="L2")
        self.session = NS(ticket_name="t", customer="c", technician="operator",
                          client_user="owner", ended_at=None, consented_at=1,
                          state="CLIENT_APPROVED")
        self.f = NS(conf={"ss97_mesh_presence":self.cfg}, session=NS(user="operator"),
                    cache=Mock(), whitelist=lambda **kw: lambda fn: fn,
                    throw=deny, PermissionError=PermissionError)
        self.api = Mock()
        self.api._authorized.return_value = "operator"
        self.api._issue.return_value = self.ticket
        self.api._session.return_value = self.session
        self.api._expired.return_value = False
        self.api.policy.settings.return_value = {"multi_track_enabled":True}
        pkg = ModuleType("test_assist")
        pkg.api = self.api
        rules = load("rules", "technician_os/rules.py")
        with patch.dict(sys.modules, {"frappe":self.f, "test_assist":pkg,
                        "softsystem97.technician_os.rules": rules}):
            pkg.mesh_presence = load("test_assist.mesh_presence","remote/mesh_presence.py")
            pkg.mesh_presence.time = Mock()
            pkg.mesh_presence.time.time.return_value = 100
            self.f.cache.get_value.return_value = ("online",99)
            self.module = load("test_assist.mesh_ticket","remote/mesh_ticket.py")

    def denied(self):
        self.assertRaises(PermissionError,self.module.handoff,"t","s")

    def test_levels(self):
        for track,level in (("L2","N2"),("BANK","N3"),("CYBER","N4")):
            self.ticket.ss97_required_track = track
            result = self.module.handoff("t","s")
            self.assertEqual(result["role"],"SS97 Technicien "+level)
            self.assertEqual(result["console"],"https://ss97.test:8443/")
            self.assertTrue(result["local_consent_required"])
        self.assertEqual(self.api._revalidate_remote_technician.call_count,3)
        self.assertEqual(self.api.historical.require_authorization.call_count,3)

    def test_disabled(self):
        del self.cfg["console_enabled"]
        self.denied()

    def test_legacy(self):
        self.api.policy.settings.return_value = {}
        self.denied()

    def test_binding(self):
        self.assertRaises(PermissionError,self.module.handoff,"other","s")
        self.assertRaises(PermissionError,self.module.handoff,"t","other")

    def test_revoked_mission(self):
        self.api._revalidate_remote_technician.side_effect = PermissionError
        self.denied()

    def test_missing_consent(self):
        for state in ("CREATED","CLIENT_READY","DECLINED","ENDED","EXPIRED"):
            self.session.state = state
            self.denied()
        self.session.state = "CLIENT_APPROVED"
        self.session.consented_at = None
        self.denied()

    def test_expired(self):
        self.api._expired.return_value = True
        self.denied()

    def test_presence(self):
        for value in (None,("offline",99),("unknown",99),("online",40)):
            self.f.cache.get_value.return_value = value
            self.denied()

    def test_owner(self):
        self.session.client_user = "other"
        self.denied()

    def test_actor(self):
        self.f.session.user = "other"
        self.denied()

    def test_ineligible_ticket(self):
        for state in ("Closed","Resolved","On Hold"):
            self.ticket.status = state
            self.denied()
        self.ticket.status = "Open"
        self.ticket.ss97_required_track = ""
        self.denied()

class Mission(unittest.TestCase):
    def setUp(self):
        self.rules = load("rules", "technician_os/rules.py")
        self.profile = NS(candidate_user="tech",state="ACTIVE",engagement="FREELANCE",track="L2")
        self.ticket = NS(name="t",status="Open",customer="c",raised_by="owner")
        self.m = NS(ticket_name="t",customer="c",technician="tech",state="IN_PROGRESS",
                    accepted_at=1,track="L2",authorization_reference="mandate",
                    created_by_user="requester",approved_by="reviewer")
        self.f = Mock()
        self.f.throw = deny
        self.f.PermissionError = PermissionError
        self.f.get_all.return_value = [NS(name="m")]
        self.f.get_doc.return_value = self.m
        self.f.get_roles.return_value = ["SS97 Technicien N2"]
        self.policy = Mock()
        self.policy.technician.return_value = "tech"
        self.policy.client_customer_for_user.return_value = "c"
        tech = Mock()
        tech._profile_for_user.return_value = self.profile
        with patch.dict(sys.modules, {"frappe":self.f,
                "softsystem97.technician_os.rules":self.rules,
                "softsystem97.technician_os":NS(api=tech),
                "softsystem97.integrations.ticket_bridge":NS(policy=self.policy)}):
            self.access = load("access","remote/access.py")

    def check(self):
        return self.access.authorize_technician_ticket(self.ticket,"tech")

    def test_exact(self):
        for track,rule in self.rules.TRACKS.items():
            self.m.track = self.profile.track = track
            self.f.get_roles.return_value = [rule["role"]]
            self.assertEqual(self.check(),("tech",track))
            self.f.get_roles.return_value.append("System Manager")
            self.assertRaises(PermissionError,self.check)

    def test_specialist_approval(self):
        self.m.approved_by = self.m.created_by_user
        for track in ("BANK","CYBER"):
            self.m.track = self.profile.track = track
            self.f.get_roles.return_value = [self.rules.TRACKS[track]["role"]]
            self.assertRaises(PermissionError,self.check)

    def test_assignment(self):
        self.policy.assigned.return_value = False
        self.assertRaises(PermissionError,self.check)

    def test_wrong_role(self):
        self.f.get_roles.return_value = ["SS97 Technicien N4"]
        self.assertRaises(PermissionError,self.check)

    def test_suspended(self):
        self.profile.state = "SUSPENDED"
        self.assertRaises(PermissionError,self.check)

    def test_wrong_customer(self):
        self.m.customer = "other"
        self.assertRaises(PermissionError,self.check)
