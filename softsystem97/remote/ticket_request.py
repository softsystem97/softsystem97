"""Help intake only. Never write an Issue, grant access or create a session."""
import frappe
from softsystem97.integrations.ticket_bridge import policy

REQUEST = "SS97 Assistance Request"
OPEN = "Demandée"


def deny():
    frappe.throw("Demande indisponible pour ce ticket.", frappe.PermissionError)


def current(ticket):
    # Both callers hold the parent Issue lock before checking pending requests.
    filters = dict(ticket=ticket.name, customer=ticket.customer,
                   requester=ticket.raised_by, state=OPEN)
    rows = frappe.db.sql(
        "SELECT name FROM `tabSS97 Assistance Request` WHERE ticket=%s "
        "AND customer=%s AND requester=%s AND state=%s LIMIT 2 FOR UPDATE",
        (ticket.name, ticket.customer, ticket.raised_by, OPEN))
    if len(rows) > 1:
        deny()
    if not rows:
        return None
    doc = frappe.get_doc(REQUEST, rows[0][0], for_update=True)
    if any(doc.get(k) != v for k, v in filters.items()):
        deny()
    return doc


def link_invitation(ticket):
    # Called only by the already-authorized invitation transaction.
    request = current(ticket)
    if request:
        request.state = "Invitation préparée"
        request.save(ignore_permissions=True)


@frappe.whitelist(methods=["POST"])
def request_help(ticket_name, action="status"):
    config = frappe.conf.get("ss97_remote_assist")
    if (not isinstance(config, dict) or config.get("enabled") is not True
            or action not in ("status", "request", "cancel")
            or not isinstance(ticket_name, str) or not ticket_name.strip()
            or len(ticket_name) > 140):
        deny()
    user = frappe.session.user
    if (not user or user in ("Guest", "Administrator")
            or frappe.db.get_value("User", user, "user_type") != "Website User"):
        deny()
    customer = policy.client_customer_for_user(user)
    ticket_name = ticket_name.strip()
    if not customer:
        deny()
    public_ref = None
    if ticket_name.startswith("SS97-TKT-"):
        public_ref = ticket_name
        matches = frappe.get_all("Issue", filters={"ss97_public_ref": public_ref,
            "customer": customer, "raised_by": user}, pluck="name", limit_page_length=2)
        if len(matches) != 1:
            deny()
        ticket_name = matches[0]
    if not frappe.db.exists("Issue", {
            "name": ticket_name, "customer": customer, "raised_by": user}):
        deny()
    ticket = frappe.get_doc("Issue", ticket_name, for_update=True)
    if (ticket.customer != customer or ticket.raised_by != user
            or ticket.name != ticket_name or (public_ref and ticket.ss97_public_ref != public_ref)):
        deny()
    request = current(ticket)
    if action == "request":
        if ticket.status not in ("Open", "Replied"):
            deny()
        if not request:
            request = frappe.get_doc(dict(doctype=REQUEST, ticket=ticket.name,
                customer=customer, requester=user, state=OPEN)).insert(ignore_permissions=True)
    elif action == "cancel" and request:
        request.state = "Annulée"
        request.save(ignore_permissions=True)
        request = None
    return {"ticket": ticket.name, "pending": bool(request)}
