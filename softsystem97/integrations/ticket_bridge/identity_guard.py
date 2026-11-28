
"""Preuve interne de creation autorisee."""
from contextvars import ContextVar
from contextlib import contextmanager
import frappe
from . import policy

_context = ContextVar("ss97_creation", default=None)

@contextmanager
def creation(doc, actor, customer):
    writer = frappe.session.user

    checks = {
        "writer_configure": writer == policy.settings().get("writer_user"),
        "writer_autorise": writer not in ("Guest", "Administrator", actor),
        "client_actif": policy.client_customer_for_user(actor) == customer,
        "client_document": doc.customer == customer,
        "demandeur_document": doc.raised_by == actor,
        "doctype_issue": doc.doctype == "Issue",
        "document_non_enregistre": not (
            doc.name and frappe.db.exists("Issue", doc.name)
        ),
    }
    failed = [key for key, value in checks.items() if not value]
    if failed:
        frappe.throw(
            "Identite invalide : " + ", ".join(failed),
            frappe.PermissionError
        )
    token = _context.set((doc, actor, customer, writer))
    try:
        yield
    finally:
        _context.reset(token)

@frappe.whitelist(methods=["POST"])
def verified_creation(ticket):
    current = _context.get()
    if current is None:
        return False
    doc, actor, customer, writer = current
    if (
        frappe.session.user != writer
        or doc.name != ticket
        or doc.doctype != "Issue"
        or doc.customer != customer
        or doc.raised_by != actor
        or actor.lower().endswith("@softsystem97.com")
        or policy.client_customer_for_user(actor) != customer
    ):
        return False
    stored = frappe.db.get_value(
        "Issue", ticket,
        ["customer", "raised_by", "owner", "contact"],
        as_dict=True
    )
    if not stored:
        return False
    if (
        stored.customer != customer
        or stored.raised_by != actor
        or stored.owner != writer
        or (stored.contact or "") != (doc.contact or "")
    ):
        return False
    email = str(
        doc.get("ss97_contact_email") or actor
    ).strip().lower()
    if email != actor.lower():
        return False
    if frappe.db.count(
        "Contact", {"email_id": email}
    ) > 1:
        return False
    if doc.contact:
        return bool(
            frappe.db.exists("Contact", {
                "name": doc.contact,
                "email_id": email,
                "user": actor
            })
            and frappe.db.exists("Dynamic Link", {
                "parenttype": "Contact",
                "parent": doc.contact,
                "link_doctype": "Customer",
                "link_name": customer
            })
        )
    return True
