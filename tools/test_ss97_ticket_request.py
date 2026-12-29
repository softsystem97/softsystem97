import importlib.util
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import Mock, patch


class Intake(unittest.TestCase):
    def setUp(self):
        self.f = f = Mock()
        f.conf = {"ss97_remote_assist":{"enabled":True}}
        f.session.user = "client"
        f.whitelist = lambda **kw: lambda fn: fn
        f.throw.side_effect = PermissionError
        f.db.get_value.return_value = "Website User"
        f.db.sql.return_value = []
        self.policy = Mock()
        self.policy.client_customer_for_user.return_value = "C"
        self.ticket = NS(name="T",customer="C",raised_by="client",status="Open")
        self.request = Mock()
        self.request.get.side_effect = dict(ticket="T",customer="C",requester="client",state="Demandée").get
        f.get_doc.side_effect = lambda dt,*a,**kw: self.ticket if dt=="Issue" else self.request
        file = Path(__file__).resolve().parents[1]/"softsystem97/remote/ticket_request.py"
        spec = importlib.util.spec_from_file_location("intake",file)
        self.api = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, {"frappe":f,
                "softsystem97.integrations.ticket_bridge":NS(policy=self.policy)}):
            spec.loader.exec_module(self.api)

    def test_public_reference(self):
        self.ticket.ss97_public_ref = "SS97-TKT-ABC"
        self.f.get_all.return_value = ["T"]
        response = self.api.request_help("SS97-TKT-ABC", "request")
        self.assertEqual(response, {"ticket":"T", "pending":True})
        self.assertEqual(self.f.get_all.call_args.kwargs["filters"],
            {"customer":"C", "raised_by":"client", "ss97_public_ref":"SS97-TKT-ABC"})

    def test_changed_or_ambiguous_reference(self):
        self.ticket.ss97_public_ref = "SS97-TKT-NEXT"
        for rows in ([], ["T"], ["T","OTHER"]):
            self.f.get_all.return_value = rows
            self.assertRaises(PermissionError,self.api.request_help,"SS97-TKT-ABC","request")
        self.request.insert.assert_not_called()

    def test_request(self):
        self.assertTrue(self.api.request_help("T","request")["pending"])
        self.assertEqual(self.f.get_doc.call_args.args[0]["doctype"],"SS97 Assistance Request")
        self.request.insert.assert_called_once()

    def test_duplicate_and_cancel(self):
        self.f.db.sql.return_value = [("R",)]
        self.assertTrue(self.api.request_help("T","request")["pending"])
        self.request.insert.assert_not_called()
        self.assertFalse(self.api.request_help("T","cancel")["pending"])
        self.assertEqual(self.request.state,"Annulée")

    def test_link(self):
        self.f.db.sql.return_value = [("R",)]
        self.api.link_invitation(self.ticket)
        self.assertEqual(self.request.state,"Invitation préparée")

    def denied(self):
        self.assertRaises(PermissionError,self.api.request_help,"T","request")
        self.request.insert.assert_not_called()

    def test_ownership(self):
        self.ticket.raised_by = "other"
        self.denied()

    def test_other_customer(self):
        self.ticket.customer = "other"
        self.denied()

    def test_staff(self):
        self.f.db.get_value.return_value = "System User"
        self.denied()

    def test_no_link(self):
        self.policy.client_customer_for_user.return_value = None
        self.denied()

    def test_closed(self):
        self.ticket.status = "Closed"
        self.denied()

    def test_disabled(self):
        self.f.conf.clear()
        self.denied()

    def test_no_consent(self):
        self.assertRaises(PermissionError,self.api.request_help,"T","approve")
