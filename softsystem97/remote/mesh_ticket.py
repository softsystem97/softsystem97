"""Authenticated handoff to the local MeshCentral console, without SSO or desktop rights."""
import frappe
from . import api, mesh_presence
from softsystem97.technician_os.rules import TRACKS


def _deny():
    frappe.throw("Assistance indisponible pour ce ticket.", frappe.PermissionError)


@frappe.whitelist(methods=["POST"])
def handoff(ticket_name, session_id):
    """Recheck the current mission and client consent at the technician's click."""
    cfg = mesh_presence._binding(session_id)
    if (cfg["ticket"] != ticket_name or cfg.get("console_enabled") is not True
            or api.policy.settings().get("multi_track_enabled") is not True):
        _deny()
    ticket = api._issue(ticket_name, lock=True)
    session = api._session(session_id, lock=True)
    if (session.ticket_name != ticket.name or session.customer != ticket.customer
            or session.client_user != ticket.raised_by or session.technician != frappe.session.user
            or session.technician in (session.client_user, cfg["reporter"])
            or ticket.status not in ("Open", "Replied")
            or session.state != "CLIENT_APPROVED" or not session.consented_at
            or session.ended_at or api._expired(session)):
        _deny()
    track = ticket.ss97_required_track
    if track not in TRACKS:
        _deny()
    # presence checks owner, assignment, active mission, mandate, payment and freshness.
    reading = mesh_presence.presence(session_id)
    if reading.get("agent_status") != "online" or api._expired(session):
        _deny()
    # Never embed an agent identifier, invitation, password or bearer token.
    # MeshCentral independently authenticates the operator and enforces local consent.
    return {"ticket": ticket.name, "role": TRACKS[track]["role"],
            "console": "https://ss97.test:8443/", "local_consent_required": True}



@frappe.whitelist(methods=["POST"])
def window_lease(ticket_name, session_id):
    """Revalidate all gates. No claim of an active or disconnected remote desktop."""
    from frappe.utils import get_datetime, now_datetime
    data = handoff(ticket_name, session_id)
    session = api._session(session_id)
    remaining = int((get_datetime(session.expires_at) - now_datetime()).total_seconds())
    if remaining <= 0 or session.state != "CLIENT_APPROVED" or session.ended_at:
        _deny()
    data["remaining_seconds"] = remaining
    return data
