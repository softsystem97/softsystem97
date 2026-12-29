"""Offline Academy contract tests: no live accounts, charges or emails."""
import importlib.util
import json
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import MagicMock, patch

BASE = Path(__file__).resolve().parents[1] / "softsystem97/softsystem97/doctype/ss97_academy_enrollment"


class AcademyEnrollmentTests(unittest.TestCase):
    def setUp(self):
        self.frappe = MagicMock()
        self.frappe.PermissionError = PermissionError
        self.frappe.ValidationError = ValueError
        self.frappe.whitelist = lambda **kw: lambda fn: fn
        self.frappe.throw.side_effect = lambda msg, exc: (_ for _ in ()).throw(exc(msg))
        self.frappe.session.user = "learner@invalid.test"
        self.frappe.db.get_value.return_value = 1
        self.frappe.db.table_exists.return_value = True
        self.frappe.conf = {}
        self.frappe.db.sql.return_value = [("learner@invalid.test",)]
        doc = types.ModuleType("frappe.model.document")
        doc.Document = object
        spec = importlib.util.spec_from_file_location("academy_offline", BASE / "ss97_academy_enrollment.py")
        self.api = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, {"frappe": self.frappe, "frappe.model.document": doc}):
            spec.loader.exec_module(self.api)

    def test_public_catalog_has_four_languages_and_no_checkout(self):
        catalog = self.api.public_catalog()
        self.assertEqual([row["track"] for row in catalog], ["CLAUDE_INIT", "CLAUDE_PRO", "CHATGPT_INIT", "CHATGPT_PRO", "GEMINI_INIT", "GEMINI_PRO",
             "NUMERIQUE_INIT", "EXCEL_BUREAUTIQUE", "IA_AVANCEE", "CYBER_FORMATION"])
        for row in catalog:
            self.assertEqual(set(row["labels"]), {"fr", "en", "es", "ht"})
            self.assertEqual(row["price_eur"], {"CLAUDE_INIT": 49, "CLAUDE_PRO": 99, "CHATGPT_INIT": 49, "CHATGPT_PRO": 99, "GEMINI_INIT": 49, "GEMINI_PRO": 99,
                "NUMERIQUE_INIT": 59, "EXCEL_BUREAUTIQUE": 89, "IA_AVANCEE": 199, "CYBER_FORMATION": 249}[row["track"]])
            self.assertFalse(row["checkout_enabled"])

    def test_enrollment_identity_bound_to_user_and_track(self):
        key = self.api.enrollment_key("a", "CHATGPT_INIT")
        self.assertEqual(key, self.api.enrollment_key("a", "CHATGPT_INIT"))
        self.assertNotEqual(key, self.api.enrollment_key("b", "CHATGPT_INIT"))
        self.assertNotEqual(key, self.api.enrollment_key("a", "CLAUDE_PRO"))
        with self.assertRaises(ValueError):
            self.api.enrollment_key("a", "ADMIN")

    def test_technician_levels_cannot_enroll_in_academy(self):
        for grade in ("N2", "N3", "N4", "L2", "BANK", "CYBER"):
            with self.subTest(grade=grade), self.assertRaises(ValueError):
                self.api.enroll(grade)
        self.frappe.get_doc.assert_not_called()

    def test_guest_and_disabled_account_denied(self):
        self.frappe.session.user = "Guest"
        with self.assertRaises(PermissionError):
            self.api.enroll("CHATGPT_INIT")
        self.frappe.session.user = "learner@invalid.test"
        self.frappe.db.get_value.return_value = 0
        with self.assertRaises(PermissionError):
            self.api.my_profile()
        self.frappe.get_doc.assert_not_called()

    def test_new_enrollment_cannot_activate_or_grant_role(self):
        self.frappe.db.get_value.side_effect = [1, None]
        doc = types.SimpleNamespace(track="CLAUDE_PRO", state="PENDING_PAYMENT", preferred_language="ht")
        self.frappe.get_doc.return_value.insert.return_value = doc
        result = self.api.enroll("CLAUDE_PRO", "ht")
        payload = self.frappe.get_doc.call_args.args[0]
        self.assertEqual(payload["student_user"], self.frappe.session.user)
        self.assertEqual(payload["state"], "PENDING_PAYMENT")
        self.assertEqual(result["state"], "PENDING_PAYMENT")
        self.frappe.get_roles.assert_not_called()

    def test_existing_enrollment_is_not_duplicated(self):
        self.frappe.db.get_value.side_effect = [1, types.SimpleNamespace(student_user=self.frappe.session.user,
            track="CHATGPT_INIT", state="PENDING_PAYMENT", preferred_language="fr")]
        self.assertEqual(self.api.enroll("CHATGPT_INIT")["state"], "PENDING_PAYMENT")
        self.frappe.get_doc.assert_not_called()

    def test_foreign_enrollment_rejected(self):
        self.frappe.db.get_value.side_effect = [1, types.SimpleNamespace(student_user="other@invalid.test",
            track="CHATGPT_INIT", state="ACTIVE", preferred_language="fr")]
        with self.assertRaises(PermissionError):
            self.api.enroll("CHATGPT_INIT")
        self.frappe.get_doc.assert_not_called()

    def test_profile_only_reads_current_user(self):
        self.frappe.db.get_value.side_effect = [1, "Learner"]
        self.frappe.get_all.return_value = []
        self.assertEqual(self.api.my_profile()["full_name"], "Learner")
        self.assertEqual(self.frappe.get_all.call_args.kwargs["filters"], {"student_user": self.frappe.session.user, "track": ["in", list(self.api.TRACKS)]})

    def test_schema_no_generic_student_permissions(self):
        schema = json.loads((BASE / "ss97_academy_enrollment.json").read_text())
        self.assertEqual({p["role"] for p in schema["permissions"]}, {"System Manager"})
        self.assertFalse(any(p.get("write") or p.get("create") for p in schema["permissions"]))
        self.assertTrue(next(f for f in schema["fields"] if f["fieldname"] == "student_track_key")["unique"])


if __name__ == "__main__":
    unittest.main()
