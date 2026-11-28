
import frappe

from softsystem97.integrations.ticket_bridge import api, policy
from softsystem97.technician_os import api as tech
from softsystem97.portal import technician_agenda

LABELS = {
    "L2": "N2 - Informatique",
    "BANK": "N3 - Banque",
    "CYBER": "N4 - Cybersecurite"
}

def prepare(context, expected_track):
    context.no_cache = 1

    if expected_track not in LABELS:
        raise frappe.PermissionError("Specialite invalide")

    if policy.settings().get("multi_track_enabled") is not True:
        raise frappe.PermissionError("Espaces non actives")

    policy.technician()

    profile = tech._my_active_profile()

    if profile.track != expected_track:
        raise frappe.PermissionError("Espace non autorise")

    context.title = LABELS[expected_track]
    context.tickets = api.list_tickets()["tickets"]
    context.appointments = technician_agenda.get_my_agenda()["entries"]
    context.notifications = api.get_notifications()["notifications"]


    from frappe.sessions import get_csrf_token
    from .specialty_languages import languages

    lang = (frappe.form_dict or {}).get("lang", "fr")
    if lang not in languages:
        lang = "fr"

    context.lang = lang
    context.ui = languages[lang]
    context.track = expected_track
    context.csrf = get_csrf_token()

    workspace = tech.get_my_workspace()
    context.missions = workspace.get("missions", [])

    context.commentable = [
        m["ticket_name"]
        for m in context.missions
        if m["state"] == "IN_PROGRESS"
    ]

    if expected_track == "L2":
        context.commentable = [
            t["name"] for t in context.tickets
        ]

    if lang != "fr":
        context.title = context.ui[expected_track]

    return context
