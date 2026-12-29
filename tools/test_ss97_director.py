import importlib.util
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import Mock, patch

class Registration(unittest.TestCase):
    def setUp(self):
        path = Path(__file__).resolve().parents[1] / 'softsystem97' / 'technician_os'
        from softsystem97.technician_os import rules
        self.api = Mock(PROFILE="SS97 Technician Profile")
        self.api._manager.return_value = "manager"
        self.api._profile_for_user.return_value = None
        self.f = Mock()
        self.f.whitelist = lambda **kw: lambda fn: fn
        self.f.throw.side_effect = PermissionError
        self.f.db.exists.return_value = False
        self.f.db.get_value.return_value = 'user'
        self.f.get_roles.return_value = ['SS97 Technicien N2']
        self.record = NS(name="r", email_id="u@test.invalid", technician_active=1,
            technician_type="Standard", exam_result="e", docstatus=0, technical_test_decision="Réussi")
        self.exam = NS(name="e", email="u@test.invalid", technician_type="Standard",
            application="r", status="Réussi", docstatus=0)
        self.user = NS(name="user",email="u@test.invalid",enabled=True,user_type="System User")
        def get_doc(kind,*args,**kw):
            if isinstance(kind,dict):
                self.created=kind
                return NS(insert=lambda **opts:NS(name='id'))
            doc={'SS97 Technician Application':self.record, 'SS97 Exam Result':self.exam, 'User':self.user}[kind]
            doc.check_permission=Mock()
            return doc
        self.f.get_doc.side_effect=get_doc
        spec=importlib.util.spec_from_file_location('softsystem97.technician_os.director',path/'director.py')
        self.mod=importlib.util.module_from_spec(spec)
        import softsystem97.technician_os as package
        with patch.dict(sys.modules,{'frappe':self.f,'frappe.utils':NS(now_datetime=lambda:1)}), patch.object(package,'api',self.api,create=True):
            spec.loader.exec_module(self.mod)

    def test_pending_only(self):
        self.assertEqual(self.mod.register('r'),'id')
        self.assertEqual((self.created['engagement'],self.created['state']),('DIRECTOR','APPLIED'))
        self.assertNotIn('activated_by',self.created)
        self.api._log.assert_called_once_with('PROFILE','id','APPLIED','manager')
        self.api._profile_for_user.return_value=NS(**self.created,name='id')
        self.assertEqual(self.mod.register('r'),'id')
        self.assertEqual(self.api._log.call_count,1)

    def test_denials(self):
        for obj,key,value in [(self.user,'enabled',False),(self.exam,'application','other'),
                (self.exam,'email','other'),(self.exam,'status','failed'),(self.exam,'docstatus',2),
                (self.record,'technician_active',False),(self.user,'name','manager')]:
            with patch.object(obj,key,value),self.assertRaises(PermissionError):
                self.mod.register('r')
        self.f.get_roles.return_value=['SS97 Technicien N2','SS97 Technicien N3']
        with self.assertRaises(PermissionError):
            self.mod.register('r')
        self.api._log.assert_not_called()

    def test_manager_required(self):
        self.api._manager.side_effect=PermissionError
        with self.assertRaises(PermissionError):
            self.mod.register('r')
        self.f.get_doc.assert_not_called()

    def test_submit_once(self):
        profile=NS(name="id", engagement="DIRECTOR", track="L2", state="APPLIED",
                   source_application="r", source_exam="e", candidate_user="user", save=Mock())
        self.api._profile_by_id.return_value=profile
        self.api._profile_for_user.return_value=profile
        for _ in range(2):
            self.assertEqual(self.mod.submit_for_review("r")["state"], "IN_REVIEW")
        profile.save.assert_called_once()
        self.api._log.assert_called_once_with("PROFILE","id","IN_REVIEW","manager")

    def test_no_reopening(self):
        profile=NS(name="id", engagement="DIRECTOR", track="L2", state="SUSPENDED",
                   source_application="r", source_exam="e", candidate_user="user", save=Mock())
        self.api._profile_by_id.return_value=profile
        self.api._profile_for_user.return_value=profile
        self.assertEqual(self.mod.submit_for_review("r")["state"],"SUSPENDED")
        profile.save.assert_not_called()
        self.api._log.assert_not_called()
