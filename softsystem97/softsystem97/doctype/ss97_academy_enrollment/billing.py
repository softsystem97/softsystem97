"""Academy billing: reuse the existing ERPNext/Stripe accounting flow.

No charges, product creation or technician role assignment occur on import.
An administrator must bind the correct submitted invoice before checkout.
"""
import json
from decimal import Decimal, InvalidOperation

import frappe

from .ss97_academy_enrollment import (
    DOCTYPE, COURSE_PRICES_MINOR, _student, _require_schema, enrollment_key,
)
from softsystem97.integrations.ticket_bridge.payment_gate import (
    SUCCESS_EVENT_TYPES, invoice_is_fully_stripe_paid,
)


def _config(track):
    config = frappe.conf.get("ss97_academy") or {}
    courses = config.get("courses", {}) if isinstance(config, dict) else {}
    course = courses.get(track) if isinstance(courses, dict) else None
    if (not isinstance(config, dict) or config.get("payments_enabled") is not True
            or not isinstance(course, dict) or course.get("ready") is not True
            or not isinstance(course.get("item_code"), str) or not course["item_code"]):
        frappe.throw("Formation commerciale non ouverte.", frappe.PermissionError)
    # Do not open sales on a readiness flag alone: every advertised language
    # must contain a valid private lesson plan before accepting a payment.
    from .learning import _lessons
    from .ss97_academy_enrollment import LANGUAGES
    for language in LANGUAGES:
        _lessons(track, language)
    return course


def _row(user, track, lock=False):
    _require_schema()
    try:
        key = enrollment_key(user, track)
    except ValueError:
        frappe.throw("Formation inconnue.", frappe.ValidationError)
    row = frappe.db.get_value(DOCTYPE, key,
        ["name", "student_user", "track", "state", "sales_invoice", "price_minor"],
        as_dict=True, for_update=lock)
    if not row or row.student_user != user or row.track != track:
        frappe.throw("Inscription inaccessible.", frappe.PermissionError)
    return row


def _invoice(user, track, invoice, price, lock=False):
    from softsystem97.integrations.ticket_bridge.policy import client_customer_for_user
    course = _config(track)
    customer = client_customer_for_user(user)
    if not customer or not isinstance(invoice, str) or not invoice:
        frappe.throw("Compte de facturation ou facture inaccessible.", frappe.PermissionError)
    if frappe.db.get_value("Sales Invoice", invoice, "customer") != customer:
        frappe.throw("Facture inaccessible.", frappe.PermissionError)
    doc = frappe.get_doc("Sales Invoice", invoice, for_update=lock)
    try:
        exact_price = Decimal(str(doc.grand_total)) * 100 == Decimal(str(price))
        single_item = (len(doc.items) == 1 and doc.items[0].item_code == course["item_code"]
                       and Decimal(str(doc.items[0].qty)) == 1)
    except (InvalidOperation, ValueError, TypeError):
        exact_price = single_item = False
    if (doc.customer != customer or doc.docstatus != 1 or doc.is_return or doc.is_pos
            or doc.currency != "EUR" or not exact_price or not single_item
            or doc.get("ss97_linked_issue")):
        frappe.throw("Facture Academy non conforme au tarif ou à la formation.", frappe.ValidationError)
    return doc


def _paid(invoice):
    from softsystem97.integrations.stripe.payment_sync import stripe_mode
    from softsystem97.integrations.stripe.settings import is_test_site
    live = stripe_mode() == "live"
    if not live and not is_test_site():
        return False
    if frappe.get_all("SS97 Stripe Event", filters={
        "invoice": invoice.name, "livemode": int(live),
        "status": ["in", ["Pending", "Failed", "Success"]],
        "event_type": ["in", ["charge.refunded", "charge.dispute.created"]]},
        pluck="name", limit_page_length=1):
        return False
    events = frappe.get_all("SS97 Stripe Event", filters={
        "invoice": invoice.name, "livemode": int(live), "status": "Success",
        "event_type": ["in", list(SUCCESS_EVENT_TYPES)]},
        fields=["status", "livemode", "event_type", "currency", "result"], limit_page_length=100)
    entries, allocations = {}, {}
    for event in events:
        try:
            result = json.loads(event.get("result") or "")
        except (TypeError, ValueError):
            continue
        name = result.get("payment_entry") if isinstance(result, dict) else None
        if not isinstance(name, str) or not name or name in entries:
            continue
        entry = frappe.db.get_value("Payment Entry", name,
            ["docstatus", "payment_type", "party_type", "party"], as_dict=True)
        if entry:
            entries[name] = entry
            allocations[name] = frappe.get_all("Payment Entry Reference", filters={
                "parent": name, "parenttype": "Payment Entry"},
                fields=["reference_doctype", "reference_name", "allocated_amount"], limit_page_length=100)
    return invoice_is_fully_stripe_paid(invoice, events, entries, allocations, livemode=live)


@frappe.whitelist(methods=["POST"])
def bind_invoice(student_user, track, invoice):
    """Explicit administrative approval; no invoice or payment is manufactured."""
    if "System Manager" not in frappe.get_roles(frappe.session.user):
        frappe.throw("Administrateur Academy requis.", frappe.PermissionError)
    row = _row(student_user, track, lock=True)
    if row.state != "PENDING_PAYMENT" or (row.sales_invoice and row.sales_invoice != invoice):
        frappe.throw("Inscription déjà traitée.", frappe.ValidationError)
    price = row.price_minor or COURSE_PRICES_MINOR[track]
    doc = _invoice(student_user, track, invoice, price, lock=True)
    if frappe.db.exists(DOCTYPE, {"sales_invoice": doc.name, "name": ["!=", row.name]}):
        frappe.throw("Facture déjà affectée.", frappe.ValidationError)
    frappe.db.set_value(DOCTYPE, row.name, {"sales_invoice": doc.name, "price_minor": price})
    return {"bound": True, "track": track}


@frappe.whitelist(methods=["POST"])
def checkout(track):
    user = _student()
    row = _row(user, track, lock=True)
    if row.state != "PENDING_PAYMENT" or not row.sales_invoice or not row.price_minor:
        frappe.throw("Inscription ou facture non disponible.", frappe.ValidationError)
    _invoice(user, track, row.sales_invoice, row.price_minor, lock=True)
    from softsystem97.integrations.stripe.checkout import create_invoice_checkout
    return create_invoice_checkout(row.sales_invoice)


@frappe.whitelist(methods=["POST"])
def refresh_payment(track):
    user = _student()
    row = _row(user, track, lock=True)
    if row.state in ("SUSPENDED", "CANCELLED") or not row.sales_invoice or not row.price_minor:
        return {"track": track, "state": row.state, "access": False}
    doc = _invoice(user, track, row.sales_invoice, row.price_minor, lock=True)
    paid = _paid(doc) is True
    state = "ACTIVE" if paid else ("SUSPENDED" if row.state == "ACTIVE" else "PENDING_PAYMENT")
    if state != row.state:
        frappe.db.set_value(DOCTYPE, row.name, "state", state)
    return {"track": track, "state": state, "access": paid}


@frappe.whitelist(methods=["POST"])
def validate_training(student_user, track, evidence):
    """Record a human review, not an automatic certificate or employment role."""
    reviewer = frappe.session.user
    if ("System Manager" not in frappe.get_roles(reviewer)
            or reviewer == student_user):
        frappe.throw("Validation par un responsable indépendant requise.", frappe.PermissionError)
    if (not isinstance(evidence, str) or not 10 <= len(evidence.strip()) <= 500
            or any(ord(c) < 32 for c in evidence)):
        frappe.throw("Référence du dossier d'évaluation obligatoire.", frappe.ValidationError)
    row = _row(student_user, track, lock=True)
    if row.state != "ACTIVE" or not row.sales_invoice or not row.price_minor:
        frappe.throw("Inscription active et réglée requise.", frappe.PermissionError)
    doc = _invoice(student_user, track, row.sales_invoice, row.price_minor, lock=True)
    if _paid(doc) is not True:
        frappe.throw("Règlement non confirmé.", frappe.PermissionError)
    from .learning import completion_verified
    language = frappe.db.get_value(DOCTYPE, row.name, "preferred_language")
    if not completion_verified(row, language):
        frappe.throw("Toutes les leçons de la formation doivent être validées.", frappe.ValidationError)
    if frappe.db.get_value(DOCTYPE, row.name, "validated_on"):
        frappe.throw("Formation déjà validée.", frappe.ValidationError)
    frappe.db.set_value(DOCTYPE, row.name, {"validation_evidence": evidence.strip(),
        "validated_by": reviewer, "validated_on": frappe.utils.now_datetime()})
    return {"validated": True, "track": track, "type": "internal_human_review"}


def require_course_access(track):
    """Server-side gate: always recheck current payment and refund evidence."""
    user = _student()
    row = _row(user, track)
    if row.state != "ACTIVE" or not row.sales_invoice or not row.price_minor:
        frappe.throw("Accès à la formation non autorisé.", frappe.PermissionError)
    doc = _invoice(user, track, row.sales_invoice, row.price_minor)
    if _paid(doc) is not True:
        frappe.throw("Règlement de la formation non confirmé.", frappe.PermissionError)
    return row
