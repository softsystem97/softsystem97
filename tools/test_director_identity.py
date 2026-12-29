import unittest
import sys
import runpy
from pathlib import Path
from unittest.mock import patch, Mock
from types import SimpleNamespace as N


class Source(unittest.TestCase):
    def setUp(self):
        import softsystem97.technician_os as package
        self.f = Mock()
        self.f.whitelist = lambda **kw: lambda fn: fn
        self.f.throw.side_effect = PermissionError
        self.api = Mock()
        self.docs = Mock()
        with patch.dict(sys.modules, {"frappe": self.f, "frappe.utils": N(getdate=lambda x=10:x, now_datetime=lambda:1),
                "softsystem97.technician_os.documents": self.docs}), patch.object(package, "api", self.api, create=True):
            self.mod = runpy.run_path(str(Path(__file__).resolve().parents[1]/"softsystem97/technician_os/director_identity.py"),
                                       run_name="softsystem97.technician_os.director_identity")
        self.p = N(track="L2",engagement="DIRECTOR",source_exam="e",candidate_user="u",source_application="a")
        self.row = N(document_type="Pièce d'identité",rejected=False,file="/private/files/id.pdf",expiry_date=11)
        self.r = N(name="a",docstatus=0,exam_result="e",email_id="a@example.invalid",documents=[self.row])
        self.u = N(name="u",enabled=True,email=self.r.email_id)
        self.info = dict(attached_to_doctype=self.mod["APPLICATION"],attached_to_name="a",file_url=self.row.file,owner="u")

    def verify(self):
        self.mod["validate_source"](self.p,self.r,self.u,self.info)

    def test_attachment(self):
        self.verify()
        self.docs.check_private_upload.assert_called_once_with(dict(owner="u",file_url=self.row.file),"u")

    def test_invalid(self):
        for obj,key,bad in [(self.row,"rejected",1),(self.row,"expiry_date",9),(self.row,"document_type","Contrat"),
                            (self.p,"track","BANK"),(self.r,"docstatus",2),(self.u,"name","b"),
                            (self.r,"email_id","wrong"),(self.r,"documents",[self.row]*2)]:
            with patch.object(obj,key,bad),self.assertRaises(ValueError):
                self.verify()
        for key in self.info.keys() - {"owner"}:
            with patch.dict(self.info,{key:"other"}),self.assertRaises(ValueError):
                self.verify()

    def test_private_check_required(self):
        self.docs.check_private_upload.side_effect=ValueError
        with self.assertRaises(ValueError):
            self.verify()

    def test_submit_once(self):
        self.p.name="p"
        self.p.state="IN_REVIEW"
        self.p.check_permission=Mock()
        self.r.check_permission=Mock()
        self.api._profile_by_id.return_value=self.p
        self.f.db.exists.side_effect=[False,True]
        self.f.get_all.return_value=["f"]
        file=Mock()
        file.name="f"
        file.as_dict.return_value=self.info
        self.f.get_doc.side_effect=[self.r,file,self.u,Mock(),self.r]
        submit=self.mod["submit_existing_identity"]
        self.assertEqual(submit("a","p"),{"state":"SUBMITTED"})
        with self.assertRaises(PermissionError):
            submit("a","p")
        self.assertEqual(self.p.state,"IN_REVIEW")
        self.api._log.assert_called_once()
        file.check_permission.assert_called_once_with("read")
