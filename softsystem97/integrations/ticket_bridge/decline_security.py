
"""Revocation immediate apres refus de mission."""
import frappe
from . import policy

def revoke(ticket, technician):
    if not frappe.db.table_exists("SS97 Remote Session"):
        frappe.throw(
            "Controle des sessions indisponible.",
            frappe.PermissionError
        )

    sessions = frappe.db.sql(
        """SELECT name FROM `tabSS97 Remote Session`
           WHERE ticket_name=%s
             AND state NOT IN
                ('ENDED','DECLINED','EXPIRED','ERROR')
           LIMIT 1 FOR UPDATE""",
        (ticket.name,)
    )
    if sessions:
        frappe.throw(
            "Fermez la session distante avant le refus.",
            frappe.PermissionError
        )

    todos = frappe.db.sql(
        """SELECT name, allocated_to FROM `tabToDo`
           WHERE reference_type='Issue'
             AND reference_name=%s
             AND status='Open' FOR UPDATE""",
        (ticket.name,)
    )
    events = frappe.db.sql(
        """SELECT name, technician, assignment
           FROM `tabSS97 Ticket Bridge Event`
           WHERE issue=%s AND action='assign'
             AND revoked=0 FOR UPDATE""",
        (ticket.name,)
    )

    if (
        len(todos) != 1
        or len(events) != 1
        or todos[0][1] != technician
        or events[0][1] != technician
        or events[0][2] != todos[0][0]
        or not policy.assigned(ticket.name, technician)
    ):
        frappe.throw(
            "Affectation incoherente.",
            frappe.PermissionError
        )

    if ticket.get("ss97_technician") not in (
        None, "", technician
    ):
        frappe.throw(
            "Affectation historique incoherente.",
            frappe.PermissionError
        )

    frappe.db.set_value(
        "SS97 Ticket Bridge Event",
        events[0][0],
        "revoked", 1,
        update_modified=False
    )

    todo = frappe.get_doc("ToDo", todos[0][0])
    todo.status = "Cancelled"
    todo.save(ignore_permissions=True)

    if ticket.get("ss97_technician") == technician:
        frappe.db.set_value(
            "Issue", ticket.name,
            "ss97_technician", None
        )

    if policy.assigned(ticket.name, technician):
        frappe.throw(
            "Revocation non confirmee.",
            frappe.PermissionError
        )
