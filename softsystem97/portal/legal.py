"""Expose only legal pages published through the ERPNext Desk."""

import frappe


PAGES = (
    ("ss97-mentions-legales", "Mentions légales"),
    ("ss97-confidentialite", "Confidentialité"),
    ("ss97-cgu", "Conditions générales d’utilisation"),
)


def published_links():
    if frappe.conf.get("ss97_legal_pages_approved") is not True:
        return []
    routes = frappe.get_all(
        "Web Page", filters={"route": ["in", [route for route, _ in PAGES]], "published": 1},
        pluck="route",
    )
    return [(route, title) for route, title in PAGES if route in routes]
