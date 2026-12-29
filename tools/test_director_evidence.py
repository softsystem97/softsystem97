from types import SimpleNamespace as NS
from unittest.mock import Mock, patch
import unittest
import test_ss97_director as base


class Evidence(unittest.TestCase):
    def setUp(self):
        base.Registration.setUp(self)
        self.p = NS(name="id", engagement="DIRECTOR", track="L2", state="IN_REVIEW",
                    source_application="r", source_exam="e", candidate_user="user", save=Mock())
        self.api._profile_for_user.return_value = self.p

    def review(self, decision="EXAM_VALIDATED"):
        return self.mod.review_evidence("r", "e", "id", decision, "verification-123")

    def test_only_exam(self):
        self.assertEqual(self.review()["state"], "EXAM_VALIDATED")
        self.api._log.assert_called_once_with("PROFILE", "id", "EXAM_VALIDATED", "manager")
        with self.assertRaises(PermissionError):
            self.review()
        self.p.save.assert_called_once()

    def test_denials(self):
        for reviewer in ("Administrator", "user", "Guest"):
            self.api._manager.return_value = reviewer
            with self.assertRaises(PermissionError):
                self.review()
        self.api._manager.return_value = "manager"
        for state in ("ACTIVE", "CONTRACT_SIGNED", "DOCUMENTS_VALIDATED"):
            with self.assertRaises(PermissionError):
                self.review(state)
        for obj, key, bad in [(self.exam, "status", "failed"), (self.p, "source_exam", "old"),
                              (self.p, "track", "BANK"), (self.p, "state", "SUSPENDED"),
                              (self.p, "engagement", "EMPLOYEE"), (self.user, "enabled", False)]:
            with patch.object(obj, key, bad), self.assertRaises(PermissionError):
                self.review()
        self.p.save.assert_not_called()

    def test_private_evidence(self):
        self.p.state = "EXAM_VALIDATED"
        self.api._documents_verified.return_value = False
        with self.assertRaises(PermissionError):
            self.review("DOCUMENTS_VALIDATED")
        self.p.save.assert_not_called()
        self.api._documents_verified.return_value = True
        self.api.reference.return_value = "verification-123"
        self.assertEqual(self.review("DOCUMENTS_VALIDATED")["state"], "DOCUMENTS_VALIDATED")
        self.assertEqual(self.p.documents_validated_by, "manager")
        self.assertFalse(hasattr(self.p, "activated_by"))
