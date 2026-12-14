"""Narrow migration of the recognized historical Ticket Libre save handler.

Preserve all current validation and server scripts. Unknown custom versions
are left untouched for an operator review; never overwrite them blindly.
"""
import frappe

LEGACY_HANDLER = "frappe.web_form.after_save = function() {\n  const doc = window.__ss97SavedDoc || frappe.web_form.doc || {};\n  const ref = doc.ss97_public_ref || doc.name || '';\n  const email = doc.ss97_contact_email || doc.raised_by || '';\n  let redirected = false;\n\n  function go() {\n    if (redirected) return;\n    redirected = true;\n    const params = new URLSearchParams({\n      created: '1',\n      ref: ref,\n      email: email\n    });\n    window.location.href = '/suivre-mon-ticket?' + params.toString();\n  }\n\n  // Idempotent server endpoint: sends immediately when possible and leaves\n  // the Issue pending for the worker when the mail provider is unavailable.\n  if (typeof frappe !== 'undefined' && frappe.call && doc.name) {\n    frappe.call({\n      method: 'ss97_ticket_brevo_flush',\n      args: { name: doc.name },\n      freeze: false,\n      callback: go,\n      error: go\n    });\n    setTimeout(go, 8000);\n  } else {\n    go();\n  }\n};"
SAFE_HANDLER = "frappe.web_form.after_save = function() {\n  const doc = window.__ss97SavedDoc || frappe.web_form.doc || {};\n  const ref = doc.ss97_public_ref || '';\n  const params = new URLSearchParams({created: '1'});\n  if (/^SS97-TKT-[A-Z0-9]+$/.test(ref)) params.set('ref', ref);\n  // The server-side notification pipeline handles email. Never put the\n  // customer's email or secret follow token in a browser tracking URL.\n  window.location.assign('/suivre-mon-ticket?' + params.toString());\n};"


def rewrite(script):
    if not isinstance(script, str):
        return script, False
    if script.count(LEGACY_HANDLER) != 1:
        return script, False
    return script.replace(LEGACY_HANDLER, SAFE_HANDLER, 1), True


def execute():
    name = "ss97-ouvrir-ticket"
    if not frappe.db.exists("Web Form", name):
        return
    form = frappe.get_doc("Web Form", name, for_update=True)
    updated, changed = rewrite(form.client_script)
    if not changed:
        if SAFE_HANDLER not in (form.client_script or ""):
            frappe.log_error(title="SS97 Ticket Libre : contrôle requis",
                message="Version personnalisée du formulaire non modifiée par la migration.")
        return
    frappe.db.set_value("Web Form", name, {"client_script": updated,
        "success_url": "/suivre-mon-ticket"})
    frappe.clear_cache(doctype="Web Form")
