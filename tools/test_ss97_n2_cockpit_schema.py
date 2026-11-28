import importlib.util
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch


PATCH = (Path(__file__).resolve().parents[1]
         / "softsystem97/patches/v1_0/n2_cockpit_schema.py")


class CockpitSchemaTests(unittest.TestCase):
    def setUp(self):
        self.frappe = MagicMock()
        def throw(message):
            raise ValueError(message)

        self.frappe.throw.side_effect = throw
        spec = importlib.util.spec_from_file_location("cockpit_schema", PATCH)
        self.schema = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, frappe=self.frappe):
            spec.loader.exec_module(self.schema)

        self.fields = {
            spec["fieldname"]: SimpleNamespace(**spec) for spec in self.schema.FIELDS
        }
        self.fields["ss97_technician"] = SimpleNamespace(fieldtype="Link", options="User")
        self.frappe.get_meta.return_value.get_field.side_effect = self.fields.get
        self.frappe.db.get_value.side_effect = (
            lambda doctype, filters, field: "Issue-" + filters["fieldname"]
        )
        self.frappe.db.has_column.return_value = True

        def update_metadata(doctype, name, changes):
            self.assertEqual(doctype, "Custom Field")
            for field, value in changes.items():
                setattr(self.fields[name.removeprefix("Issue-")], field, value)

        self.frappe.db.set_value.side_effect = update_metadata

    def test_legacy_issue_fields_are_upgraded_in_place(self):
        diagnostic = self.fields["ss97_diagnostic"]
        diagnostic.fieldtype = "Text Editor"
        diagnostic.read_only = 0
        security = self.fields["ss97_security_suspend"]
        security.read_only = 0
        security.default = "0"

        result = self.schema.execute()

        self.assertEqual(result["created"], 0)
        self.assertEqual(diagnostic.fieldtype, "Text Editor")
        self.assertEqual(diagnostic.read_only, 1)
        self.assertEqual((security.read_only, security.default), (1, "1"))
        self.frappe.db.updatedb.assert_called_once_with("Issue")
        self.assertEqual(self.schema.preflight()["conflicts"], [])
        self.assertEqual(self.frappe.db.set_value.call_count, 2)

        self.schema.execute()
        self.assertEqual(self.frappe.db.set_value.call_count, 2)
        self.frappe.get_doc.assert_not_called()

    def test_incompatible_types_block_before_changes(self):
        self.fields["ss97_diagnostic"].fieldtype = "Data"
        self.fields["ss97_security_suspend"].default = "0"

        with self.assertRaisesRegex(ValueError, "ss97_diagnostic: type incompatible"):
            self.schema.execute()

        self.frappe.db.set_value.assert_not_called()
        self.frappe.db.updatedb.assert_not_called()
        self.frappe.get_doc.assert_not_called()

    def test_actor_field_uses_text_for_new_sites_and_keeps_legacy_link(self):
        actor = self.fields.pop("ss97_resolved_by")
        self.frappe.get_doc.return_value.insert.side_effect = (
            lambda: self.fields.update(ss97_resolved_by=actor)
        )
        self.schema.execute()
        definition = self.frappe.get_doc.call_args.args[0]
        self.assertEqual(definition["fieldtype"], "Small Text")
        self.assertIsNone(definition["options"])

        actor.fieldtype = "Link"
        actor.options = "User"
        self.assertEqual(self.schema.preflight()["conflicts"], [])
        actor.options = "Contact"
        self.assertEqual(
            self.schema.preflight()["conflicts"], ["ss97_resolved_by: lien incompatible"]
        )
