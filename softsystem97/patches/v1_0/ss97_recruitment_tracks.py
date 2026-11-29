"""Repair the empty technician-track selector on the live SS97 Job Applicant Web Form.

The migration changes only the SS97 recruitment form and its backing custom
field. It never creates applicants, grants roles, or approves documents.
"""

import frappe

from softsystem97.recruitment.validation import TRACK_OPTIONS, TRACKS


def applicant_options(existing):
    # Keep previously stored choices valid when staff edit older applicants.
    return "\n".join(dict.fromkeys(("", *((existing or "").splitlines()), *TRACKS)))


def execute():
    for row in frappe.get_all(
        "Custom Field", filters={"dt": "Job Applicant", "fieldname": "technician_type"},
        fields=["name", "options", "fieldtype"],
    ):
        if row.fieldtype == "Select":
            options = applicant_options(row.options)
            if row.options != options:
                frappe.db.set_value("Custom Field", row.name, "options", options)

    # A site customization can override the Custom Field's Select options.
    override = frappe.db.get_value(
        "Property Setter",
        {"doc_type": "Job Applicant", "field_name": "technician_type", "property": "options"},
        ["name", "value"],
        as_dict=True,
    )
    if override:
        options = applicant_options(override.value)
        if override.value != options:
            frappe.db.set_value("Property Setter", override.name, "value", options)
    frappe.clear_cache(doctype="Job Applicant")

    # Preserve all other Web Forms and their operator-specific configurations.
    forms = frappe.get_all("Web Form", filters={"route": "ss97-job-apply"},
                           fields=["name"], limit_page_length=2)
    if len(forms) == 1:
        web_form = frappe.get_doc("Web Form", forms[0].name)
        if web_form.doc_type == "Job Applicant":
            changed = False
            for row in web_form.web_form_fields:
                if row.fieldname == "technician_type" and row.fieldtype == "Select":
                    if row.options != TRACK_OPTIONS:
                        row.options = TRACK_OPTIONS
                        changed = True
                    if not row.reqd:
                        row.reqd = 1
                        changed = True
            if changed:
                web_form.save(ignore_permissions=True)

    frappe.clear_cache(doctype="Web Form")
