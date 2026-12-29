"""Repair only the legacy notification marker in two known SS97 rich text pages."""
import frappe

ROUTES = ("espace-client/profil-contenu", "espace-client/parametres-contenu")


def execute():
    for route in ROUTES:
        names = frappe.get_all("Web Page", filters={"route": route}, pluck="name",limit_page_length=2)
        if len(names) != 1:
            continue
        page = frappe.get_doc("Web Page", names[0], for_update=True)
        if page.route != route or page.content_type != "Rich Text":
            continue
        source = page.main_section or ""
        fixed = source.replace("window.__ss97NotifBell", "window.ss97NotifBell")
        if fixed != source:
            page.main_section = fixed
            page.save()
