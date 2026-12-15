"""Verify guest return URLs without a Frappe bench."""
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit


class RemoteLogin(unittest.TestCase):
    def target(self, **args):
        frappe = SimpleNamespace(session=SimpleNamespace(user="Guest"), form_dict=args)
        context = SimpleNamespace()
        with patch.dict(sys.modules, {"frappe": frappe}):
            page = Path(__file__).resolve().parents[1] / "softsystem97/www/ss97-remote-assist.py"
            runpy.run_path(str(page))["get_context"](context)
        url = urlsplit(context.remote_login)
        self.assertEqual(url.path, "/login")
        return parse_qs(url.query)["redirect-to"][0]

    def test_return_preserves_ticket_and_audience_only(self):
        for role in ("client", "technician"):
            target = urlsplit(self.target(ticket="ISS-123", audience=role, code="123456789",
                                          **{"redirect-to": "//external.invalid"}))
            self.assertEqual(target.path, "/ss97-remote-assist")
            self.assertEqual(parse_qs(target.query), {"ticket": ["ISS-123"], "audience": [role]})

    def test_invalid_ticket(self):
        for ticket in ("", "a" * 141, ["ISS-1"], "a\nb"):
            self.assertEqual(self.target(ticket=ticket), "/ss97-remote-assist")


if __name__ == "__main__":
    unittest.main()
