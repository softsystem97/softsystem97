import runpy
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch


class DirectorPage(unittest.TestCase):
    def test_controller_and_visibility(self):
        page = Path(__file__).resolve().parents[1] / "softsystem97/www/administration-dirigeant-n2.html"
        self.assertIn("if can_register", page.read_text())
        controller = page.with_name(page.stem.replace("-", "_") + ".py")
        for user, roles, allowed in [("Guest", [], False), ("tech", ["SS97 Technicien N2"], False),
                                     ("admin", ["System Manager"], True)]:
            frappe = SimpleNamespace(session=SimpleNamespace(user=user), get_roles=lambda: roles)
            context = SimpleNamespace()
            with patch.dict(sys.modules, {"frappe": frappe}):
                runpy.run_path(str(controller))["get_context"](context)
            self.assertEqual(context.no_cache, 1)
            self.assertIs(context.can_register, allowed)
