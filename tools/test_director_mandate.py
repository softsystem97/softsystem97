import runpy
import sys
import unittest
from unittest.mock import patch, Mock
from pathlib import Path
from types import SimpleNamespace


class Mandates(unittest.TestCase):
    def test_scope(self):
        f=Mock()
        f.whitelist=lambda **kw:lambda func:func
        with patch.dict(sys.modules, {"frappe":f}):
            valid=runpy.run_path(str(Path(__file__).resolve().parents[1]/"softsystem97/technician_os/director_access.py"))["valid"]
        original=dict(track="L2",engagement="DIRECTOR",state="ACTIVE",candidate_user="owner",
                      source_exam="exam",source_application="application",activated_by="reviewer",
                      verification_reference="id",director_mandate="mandate",documents_validated_by="reviewer")
        self.assertTrue(valid(SimpleNamespace(**original),"owner"))
        self.assertFalse(valid(SimpleNamespace(**original),"other"))
        for key in original:
            self.assertFalse(valid(SimpleNamespace(**{**original,key:""}),"owner"))
        for key, values in {"activated_by":["owner","Administrator","Guest"],
                            "documents_validated_by":["owner","Administrator","Guest"],
                            "track":["BANK","CYBER"],"state":["IN_REVIEW","SUSPENDED"],
                            "engagement":["EMPLOYEE","FREELANCE"]}.items():
            for value in values:
                self.assertFalse(valid(SimpleNamespace(**{**original,key:value}),"owner"))

