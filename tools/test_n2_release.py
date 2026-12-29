import sys
import unittest
import runpy
import json
from pathlib import Path
from unittest.mock import patch, Mock
from types import SimpleNamespace as NS
import test_ss97_director as base
import softsystem97.technician_os as module

ROOT = Path(__file__).resolve().parents[1] / "softsystem97"


class Release(unittest.TestCase):
    def setUp(self):
        base.Registration.setUp(self)
        self.api._user.return_value="user"
        self.p = NS(name="profile",candidate_user="user",state="IN_REVIEW",track="L2",
                    engagement="DIRECTOR",source_exam="e",source_application="r",
                    documents_validated_by="manager",verification_reference="doc-ok",save=Mock(),check_permission=Mock())
        self.api._profile_for_user.return_value=self.p
        self.api._profile_by_id.return_value=self.p

    def submit(self):
        with patch.dict(sys.modules,{"frappe.utils.pdf":NS(get_pdf=lambda html:b"pdf")}):
            self.mod.submit_exam_record()

    def test_submit_owned_exam(self):
        self.submit()
        self.api.submit_private_document.assert_called_once_with("DIPLOMA","id")
        self.assertEqual(self.created['is_private'],1)
        self.p.save.assert_not_called()

    def test_wrong_exam_owner_or_result(self):
        for obj,key,value in [(self.exam,"status","Échec"),(self.exam,"application","x"),
            (self.p,"candidate_user","other"),(self.p,"track","BANK"),(self.p,"state","ACTIVE")]:
            with patch.object(obj,key,value),self.assertRaises(PermissionError):
                self.submit()
        self.api.submit_private_document.assert_not_called()

    def decide(self,action):
        self.f.get_roles.side_effect=lambda user: ["System Manager"] if user=="manager" else ["SS97 Technicien N2"]
        self.api.reference.return_value="ref-12345"
        with patch.dict(sys.modules,{"frappe":self.f}), patch.object(module,"api",self.api,create=True),patch.object(module,"director",self.mod,create=True):
            f=runpy.run_module("softsystem97.technician_os.director_access")["mandate"]
            return f("profile",action,"ref-12345")

    def test_mandate_then_suspend(self):
        self.p.state="DOCUMENTS_VALIDATED"
        self.api._documents_verified.return_value=True
        self.assertEqual(self.decide("AUTHORIZE")["state"],"ACTIVE")
        self.assertEqual(self.decide("SUSPEND")["state"],"SUSPENDED")
        self.assertEqual(self.p.director_suspension_reason,"ref-12345")
        self.assertEqual(self.p.director_suspended_by,"manager")

    def test_approval_denied(self):
        with self.assertRaises(PermissionError): self.decide("AUTHORIZE")
        self.p.state="DOCUMENTS_VALIDATED"
        for actor in ["user","Administrator","Guest"]:
            self.api._manager.return_value=actor
            with self.assertRaises(PermissionError): self.decide("AUTHORIZE")
        self.api._manager.return_value="manager"
        self.api._documents_verified.return_value=False
        with self.assertRaises(PermissionError): self.decide("AUTHORIZE")
        self.p.save.assert_not_called()

    def test_profile_schema(self):
        d=json.loads((ROOT/'softsystem97/doctype/ss97_technician_profile/ss97_technician_profile.json').read_text())
        self.assertEqual(set(d["field_order"]),{f['fieldname'] for f in d['fields']})
        self.assertFalse(any(x.get("write") for x in d["permissions"]))

    def test_specific_repair_idempotent(self):
        with patch.dict(sys.modules,{"frappe":self.f}):
            patcher=runpy.run_path(str(ROOT/'patches/v1_0/portal_render.py'))
            pages={k:NS(route=k,content_type="Rich Text",main_section="window.__ss97NotifBell",save=Mock()) for k in patcher['ROUTES']}
            self.f.get_all.side_effect=lambda *a,**kw:[kw['filters']['route']]
            self.f.get_doc.side_effect=lambda dt,name,**kw:pages[name]
            patcher["execute"]()
            patcher["execute"]()
            for page in pages.values():
                self.assertNotIn(".__",page.main_section)
                page.save.assert_called_once()
