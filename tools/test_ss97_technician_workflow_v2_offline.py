"""Regression gates for candidate self-service, email queue and settlement safety."""

import ast
import importlib
import io
import json
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from softsystem97.technician_os.training import COURSES, course_for_track


ROOT = Path(__file__).resolve().parents[1]


class TechnicianWorkflowV2Tests(unittest.TestCase):
    def test_guest_signup_link_uses_existing_login_signup_form(self):
        source = (ROOT / "softsystem97/www/ss97-tech-os.html").read_text(encoding="utf-8")
        self.assertIn('/login?redirect-to=%2Fss97-tech-os#signup', source)
        self.assertNotIn('href="/signup?', source)

    def test_training_not_mixed_across_tracks(self):
        self.assertEqual(set(COURSES), {"L2", "BANK", "CYBER"})
        for track in COURSES:
            with self.subTest(track=track):
                lessons = course_for_track(track)
                self.assertEqual(len(lessons), 6)
                self.assertEqual([lesson["number"] for lesson in lessons], list(range(1, 7)))
                self.assertTrue(all(lesson["title"] and lesson["objective"] for lesson in lessons))
        self.assertNotEqual(COURSES["L2"], COURSES["BANK"])
        self.assertNotEqual(COURSES["BANK"], COURSES["CYBER"])

    def test_training_unknown_track_fails_closed(self):
        with self.assertRaises(ValueError):
            course_for_track("N5")

    def test_link_public_application_to_employee_profile(self):
        fake_frappe = types.ModuleType("frappe")
        fake_frappe.__path__ = []
        fake_frappe.PermissionError = PermissionError
        fake_frappe.throw = Mock(side_effect=lambda message, error: (_ for _ in ()).throw(error(message)))
        fake_frappe.whitelist = lambda **_kw: lambda func: func
        fake_utils = types.ModuleType("frappe.utils")
        fake_utils.now_datetime = lambda: None
        candidate = "candidate@example.test"
        manager = "manager@example.test"
        applicant = Mock(name="applicant")
        applicant.name = "HR-APP-00001"
        record = {"technician_type": "Standard", "email_id": candidate, "status": "Open"}
        applicant.get.side_effect = record.get
        fake_frappe.get_doc = Mock(return_value=applicant)
        fake_frappe.get_roles = Mock(return_value=["All", "Website User"])
        account = {"name": candidate, "email": candidate, "enabled": 1, "user_type": "Website User"}
        fake_frappe.db = Mock()
        def get_value(doctype, _selector, field, **kwargs):
            if doctype != "User":
                return None
            if kwargs.get("as_dict"):
                return types.SimpleNamespace(**{key: account[key] for key in field})
            return account[field]

        fake_frappe.db.get_value.side_effect = get_value
        fake_frappe.db.sql.return_value = [(candidate,)]
        with patch.dict(sys.modules, {"frappe": fake_frappe, "frappe.utils": fake_utils}):
            module = importlib.import_module("softsystem97.technician_os.api")
            try:
                module._enabled = Mock()
                module._manager = Mock(return_value=manager)
                module._profile_for_user = Mock(return_value=None)
                profile = types.SimpleNamespace(name="profile", track="L2", state="APPLIED",
                                                engagement="EMPLOYEE")
                module._create_candidate_profile = Mock(return_value=profile)
                for selected, track in (("Standard", "L2"), ("N2", "L2"), ("Banque", "BANK"),
                                        ("N3", "BANK"), ("N4", "CYBER")):
                    with self.subTest(selected=selected):
                        record["technician_type"] = selected
                        profile.track = track
                        self.assertEqual(module.link_job_applicant(applicant.name)["state"], "APPLIED")
                        module._create_candidate_profile.assert_called_with(
                            candidate, track, "EMPLOYEE", manager, applicant.name,
                        )
                applicant.check_permission.assert_called_with("read")
                profile.get = lambda field: getattr(profile, field, None)
                profile.save = Mock()
                module._profile_for_user.return_value = profile
                module._log = Mock()
                module._create_candidate_profile.reset_mock()
                self.assertEqual(module.link_job_applicant(applicant.name)["profile_id"], "profile")
                self.assertEqual(profile.job_applicant, applicant.name)
                self.assertEqual(module.link_job_applicant(applicant.name)["profile_id"], "profile")
                profile.save.assert_called_once_with(ignore_permissions=True)
                module._create_candidate_profile.assert_not_called()
                for roles in (["All", "Website User", "Customer"], ["System Manager"]):
                    fake_frappe.get_roles.return_value = roles
                    with self.assertRaises(PermissionError):
                        module.link_job_applicant(applicant.name)
                fake_frappe.get_roles.return_value = ["All", "Website User"]
                account["user_type"] = "System User"
                with self.assertRaises(PermissionError):
                    module.link_job_applicant(applicant.name)
                account["user_type"] = "Website User"
                record["status"] = "Rejected"
                with self.assertRaises(PermissionError):
                    module.link_job_applicant(applicant.name)
                profile.state = "DOCUMENTS_VALIDATED"
                profile.name = "p" * 36
                module._profile_by_id = Mock(return_value=profile)
                profile.candidate_user = candidate
                with self.assertRaises(PermissionError):
                    module.review_profile(profile.name, "CONTRACT_SIGNED", "signed-external")
            finally:
                sys.modules.pop("softsystem97.technician_os.api", None)
                sys.modules.pop("softsystem97.technician_os.notices", None)

    def test_self_enrollment_rejects_clients_and_multiple_track_roles(self):
        fake_frappe = types.ModuleType("frappe")
        fake_frappe.__path__ = []
        fake_frappe.get_roles = lambda _user: ["All", "Website User", "Customer"]
        fake_frappe.db = types.SimpleNamespace(
            get_value=lambda *_args: "Website User",
        )
        fake_frappe.whitelist = lambda **_kw: lambda func: func
        fake_utils = types.ModuleType("frappe.utils")
        fake_utils.now_datetime = lambda: None
        fake_frappe.utils = fake_utils
        with patch.dict(sys.modules, {"frappe": fake_frappe, "frappe.utils": fake_utils}):
            module = importlib.import_module("softsystem97.technician_os.api")
            try:
                self.assertFalse(module._can_apply("person@example.test"))
                fake_frappe.get_roles = lambda _user: ["All", "Website User", "SS97 Technicien N4"]
                self.assertFalse(module._can_apply("person@example.test"))
                fake_frappe.get_roles = lambda _user: ["All", "Website User"]
                self.assertTrue(module._can_apply("person@example.test"))
                fake_frappe.db.get_value = lambda *_args: "System User"
                self.assertFalse(module._can_apply("person@example.test"))
            finally:
                sys.modules.pop("softsystem97.technician_os.api", None)
                sys.modules.pop("softsystem97.technician_os.notices", None)

    def test_private_doctypes_only_manager_can_read(self):
        for name in ("ss97_technician_document", "ss97_technician_notice",
                     "ss97_technician_settlement"):
            with self.subTest(name=name):
                path = ROOT / f"softsystem97/softsystem97/doctype/{name}/{name}.json"
                schema = json.loads(path.read_text(encoding="utf-8"))
                self.assertEqual(schema["permissions"], [{
                    "role": "System Manager", "read": 1, "report": 1,
                }])

    def test_settlement_unique_mission_and_no_bank_details(self):
        path = (ROOT / "softsystem97/softsystem97/doctype/ss97_technician_settlement"
                / "ss97_technician_settlement.json")
        schema = json.loads(path.read_text(encoding="utf-8"))
        mission = next(field for field in schema["fields"] if field["fieldname"] == "mission")
        self.assertEqual(mission["unique"], 1)
        self.assertEqual(set(next(field for field in schema["fields"]
                                  if field["fieldname"] == "state")["options"].splitlines()),
                         {"REVIEW_REQUIRED", "APPROVED"})
        self.assertFalse(any(field["fieldname"] in {"rib", "iban", "bank_account"}
                             for field in schema["fields"]))

    def test_settlement_explicit_dual_approval_no_payout_method(self):
        source = (ROOT / "softsystem97/technician_os/api.py").read_text(encoding="utf-8")
        functions = {n.name for n in ast.parse(source).body if isinstance(n, ast.FunctionDef)}
        self.assertTrue({"prepare_settlement", "approve_settlement"} <= functions)
        self.assertIn('"reviewed_by": reviewer, "state": "VERIFIED"', source)
        self.assertIn('mission.state != "CLIENT_ACCEPTED"', source)
        self.assertIn("manager in {settlement.prepared_by, mission.technician, mission.created_by_user}", source)
        self.assertNotIn("stripe.Transfer.create", source)
        self.assertNotIn("payouts.create", source)
        self.assertNotIn("create_payout", source)

    def test_mail_outbox_requires_enabled_flag_and_never_includes_private_files(self):
        source = (ROOT / "softsystem97/technician_os/notices.py").read_text(encoding="utf-8")
        self.assertIn('get("enabled") is True', source)
        self.assertIn("enqueue_after_commit=True", source)
        self.assertIn("delayed=True", source)
        self.assertIn("attachments=[]", source)
        self.assertIn('notice.state = "QUEUED"', source)
        self.assertNotIn("DELIVERED", source)
        self.assertNotIn("allow_guest=True", source)

    def test_notices_use_one_key_per_recorded_transition(self):
        path = (ROOT / "softsystem97/softsystem97/doctype/ss97_technician_notice"
                / "ss97_technician_notice.json")
        schema = json.loads(path.read_text(encoding="utf-8"))
        key = next(field for field in schema["fields"] if field["fieldname"] == "event_key")
        self.assertEqual(key["unique"], 1)
        self.assertIn("HELD", next(field for field in schema["fields"]
                                   if field["fieldname"] == "state")["options"])

    def test_notice_retry_never_sends_when_flag_is_off(self):
        source = (ROOT / "softsystem97/technician_os/api.py").read_text(encoding="utf-8")
        self.assertIn('def retry_candidate_notice(notice_id):', source)
        self.assertIn('if not _mail_enabled():', source)
        self.assertIn('if notice.state not in {"HELD", "ERROR"}:', source)

    def test_verified_identity_and_diploma_stay_private_until_activation(self):
        from reportlab.pdfgen.canvas import Canvas

        def make_pdf(title):
            output = io.BytesIO()
            pdf_writer = Canvas(output)
            pdf_writer.drawString(35, 740, title)
            pdf_writer.showPage()
            pdf_writer.save()
            return output.getvalue()

        file_contents = {"identity": make_pdf("PASSPORT"),
                         "diploma": make_pdf("DIPLOME INFORMATIQUE")}
        fake_frappe = types.ModuleType("frappe")
        fake_frappe.__path__ = []
        fake_frappe.whitelist = lambda **_kw: lambda func: func
        fake_utils = types.ModuleType("frappe.utils")
        fake_utils.now_datetime = lambda: None
        fake_frappe.utils = fake_utils
        documents = [types.SimpleNamespace(
            category=category, candidate_user="candidate@test.invalid",
            state="VERIFIED", file=category.lower(),
        ) for category in ("IDENTITY", "DIPLOMA")]
        files = {category.lower(): {
            "owner": "candidate@test.invalid", "is_private": 1,
            "file_url": f"/private/files/{category.lower()}.pdf",
            "file_name": f"{category.lower()}.pdf", "file_size": 1000,
            "attached_to_doctype": "", "attached_to_name": "",
        } for category in ("IDENTITY", "DIPLOMA")}
        fake_frappe.get_all = lambda *_args, **_kwargs: documents
        fake_frappe.get_doc = lambda _doctype, filename: types.SimpleNamespace(
            get_content=lambda: file_contents[filename]
        )
        fake_frappe.db = types.SimpleNamespace(
            get_value=lambda _doctype, filename, *_args, **_kwargs: files.get(filename)
        )
        with patch.dict(sys.modules, {"frappe": fake_frappe, "frappe.utils": fake_utils}):
            module = importlib.import_module("softsystem97.technician_os.api")
            try:
                profile = types.SimpleNamespace(name="profile-1", candidate_user="candidate@test.invalid")
                self.assertTrue(module._documents_verified(profile))
                files["identity"]["is_private"] = 0
                self.assertFalse(module._documents_verified(profile))
                files["identity"]["is_private"] = 1
                files["identity"]["file_url"] = "https://elsewhere.test/identity.pdf"
                self.assertFalse(module._documents_verified(profile))
                files["identity"]["file_url"] = "/private/files/identity.pdf"
                files["diploma"]["owner"] = "another-user@test.invalid"
                self.assertFalse(module._documents_verified(profile))
                files["diploma"]["owner"] = "candidate@test.invalid"
                documents.pop()
                self.assertFalse(module._documents_verified(profile))
            finally:
                sys.modules.pop("softsystem97.technician_os.api", None)
                sys.modules.pop("softsystem97.technician_os.notices", None)

    def test_sensitive_mission_second_approval_rechecks_live_assignment(self):
        fake_frappe = types.ModuleType("frappe")
        fake_frappe.__path__ = []
        fake_frappe.PermissionError = PermissionError
        fake_frappe.throw = lambda msg, kind=PermissionError: (_ for _ in ()).throw(kind(msg))
        fake_frappe.whitelist = lambda **_kw: lambda fn: fn
        fake_utils = types.ModuleType("frappe.utils")
        fake_utils.now_datetime = lambda: None
        fake_frappe.utils = fake_utils
        with patch.dict(sys.modules, {"frappe": fake_frappe, "frappe.utils": fake_utils}):
            module = importlib.import_module("softsystem97.technician_os.api")
            try:
                mission = types.SimpleNamespace(
                    name="m" * 36, track="CYBER", state="PENDING_APPROVAL",
                    created_by_user="manager1@test.invalid", technician="tech@test.invalid",
                    authorization_reference="AUTH-CYBER-WRITTEN", save=lambda **_kw: None,
                )
                module._enabled = lambda: None
                module._manager = lambda: "manager2@test.invalid"
                module._mission_by_id = lambda *_args, **_kw: mission
                module._log = lambda *_args: None
                module._active_assignment_ticket = lambda _mission: (_ for _ in ()).throw(
                    PermissionError("Affectation révoquée")
                )
                with self.assertRaises(PermissionError):
                    module.approve_sensitive_mission(mission.name)
                self.assertEqual(mission.state, "PENDING_APPROVAL")
                module._active_assignment_ticket = lambda _mission: types.SimpleNamespace(
                    raised_by="manager2@test.invalid"
                )
                with self.assertRaises(PermissionError):
                    module.approve_sensitive_mission(mission.name)
                self.assertEqual(mission.state, "PENDING_APPROVAL")
            finally:
                sys.modules.pop("softsystem97.technician_os.api", None)
                sys.modules.pop("softsystem97.technician_os.notices", None)


if __name__ == "__main__":
    unittest.main()
