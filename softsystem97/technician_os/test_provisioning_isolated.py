"""Run with python test_provisioning_isolated.py. No site or database needed."""
from pathlib import Path
from unittest import TestCase, main
from unittest.mock import Mock
from types import SimpleNamespace
import sys
from unittest.mock import patch


class TestProvisioning(TestCase):
    def setUp(self):
        f = self.f = Mock()
        f.whitelist.side_effect = lambda **kw: lambda fn: fn
        f.throw.side_effect = PermissionError
        f.db.count.return_value = 1
        self.api = Mock()
        self.api.SAFE_CANDIDATE_ROLES = {"All"}
        self.api._manager.return_value = "manager"
        self.p = self.api._profile_by_id.return_value
        self.p.configure_mock(candidate_user="candidate", state="CONTRACT_SIGNED",
                              track="L2", engagement="FREELANCE")
        self.account = f.get_doc.return_value
        self.account.user_type = "Website User"
        f.get_roles.return_value = ["All"]
        module = {"__package__": "fake_os"}
        path = Path(__file__).with_name("provisioning.py")
        with patch.dict(sys.modules, {"frappe": f, "fake_os": SimpleNamespace(api=self.api)}):
            exec(compile(path.read_text(), str(path), "exec"), module)
        self.activate = module["activate_n2"]
        self.prepare = module["prepare_writer"]
        self.writer = module["WRITER"]
        self.n2 = module["N2"]
        f.conf.get.return_value = dict(enabled=False, writer_user=self.writer,
                                       technician_role=self.n2, profile_required=True)

    def test_role_then_review(self):
        self.f.get_roles.side_effect = [["All"], ["All", self.n2]]
        self.activate("id")
        self.account.append.assert_called_once_with("roles", {"role": self.n2})
        self.api.review_profile.assert_called_once_with("id", "ACTIVE")

    def test_refusals(self):
        for key, value in [("track", "CYBER"), ("track", "BANK"), ("state", "APPLIED"),
                           ("candidate_user", "manager"), ("contract_reference", "")]:
            with patch.object(self.p, key, value), self.assertRaises(PermissionError):
                self.activate("id")
        self.f.get_roles.return_value = ["Customer"]
        with self.assertRaises(PermissionError):
            self.activate("id")
        self.account.save.assert_not_called()

    def test_failure_propagates_without_commit(self):
        self.api.review_profile.side_effect = ValueError
        with self.assertRaises(ValueError):
            self.activate("id")
        self.account.save.assert_called_once()
        self.f.db.commit.assert_not_called()

    def test_no_writer_reuse(self):
        with self.assertRaises(PermissionError):
            self.prepare()
        self.f.get_doc.assert_not_called()

    def test_writer(self):
        self.f.db.exists.side_effect = [True, False]
        self.account.insert.return_value = SimpleNamespace(
            name=self.writer, enabled=1, user_type="System User")
        self.f.get_roles.return_value = ["Support Team", "Desk User"]
        self.assertTrue(self.prepare()["created"])


if __name__ == "__main__":
    main()
