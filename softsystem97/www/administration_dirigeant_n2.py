import frappe

no_cache = 1


def get_context(context):
    context.no_cache = 1
    context.title = "Profil dirigeant N2"
    context.can_register = (frappe.session.user != "Guest"
                            and "System Manager" in frappe.get_roles())
