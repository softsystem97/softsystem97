from urllib.parse import urlencode

import frappe


def get_context(context):
    context.no_cache = 1
    context.is_guest = frappe.session.user == "Guest"
    if context.is_guest:
        target = "/ss97-remote-assist"
        args = frappe.form_dict or {}
        ticket = args.get("ticket")
        if isinstance(ticket, str) and 0 < len(ticket.strip()) <= 140 and ticket.isprintable():
            audience = "client" if args.get("audience") == "client" else "technician"
            target += "?" + urlencode({"ticket": ticket.strip(), "audience": audience})
        context.remote_login = "/login?" + urlencode({"redirect-to": target})
    context.title = "SS97 Remote Assist"
