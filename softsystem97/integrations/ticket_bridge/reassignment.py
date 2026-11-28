"""Reattribution controlee apres refus de mission."""

import hashlib
from uuid import uuid4

import frappe

from . import (
    api, policy, historical, payment_gate,
    auto_dispatch, dispatch_scheduler
)

from softsystem97.technician_os import api as tech
from softsystem97.technician_os.rules import (
    TRACKS, SENSITIVE_TRACKS, fee_eur, reference
)


@frappe.whitelist(methods=["POST"])
def reassign_declined(
    mission_id,
    authorization_reference=""
):
    policy.dispatcher()
    tech._enabled()
    tech._manager()

    cfg = policy.settings()

    if cfg.get("auto_dispatch_enabled") is not True:
        return {"state": "disabled"}

    if cfg.get("multi_track_enabled") is not True:
        return {"state": "disabled"}

    if historical.enabled():
        return {"state": "manual_review"}

    if cfg.get("enforce_paid_interventions") is not True:
        frappe.throw(
            "Paiement obligatoire.",
            frappe.PermissionError
        )

    initial = tech._mission_by_id(mission_id)

    issue = api._issue(
        initial.ticket_name, lock=True
    )

    issue.check_permission("write")

    mission = tech._mission_by_id(
        mission_id, lock=True
    )

    if (
        mission.state != "DECLINED"
        or mission.ticket_name != issue.name
        or mission.customer != issue.customer
        or issue.status != "Open"
    ):
        return {"state": "manual_review"}

    track = issue.get("ss97_required_track")

    if track not in TRACKS or track != mission.track:
        return {"state": "manual_review"}

    if not payment_gate.issue_has_verified_stripe_payment(
        issue.name
    ):
        return {"state": "waiting_payment"}

    routes = dispatch_scheduler.configuration()

    if issue.name not in routes:
        return {"state": "not_configured"}

    previous = frappe.get_all(
        tech.MISSION,
        filters={"ticket_name": issue.name},
        fields=["name", "technician", "state"]
    )

    if any(m.state != "DECLINED" for m in previous):
        return {"state": "manual_review"}

    if frappe.db.exists(
        tech.SETTLEMENT,
        {"mission": ["in", [m.name for m in previous]]}
    ):
        return {"state": "manual_review"}

    if not frappe.db.table_exists("SS97 Remote Session"):
        return {"state": "manual_review"}

    if frappe.db.sql(
        """SELECT name FROM `tabSS97 Remote Session`
           WHERE ticket_name=%s
             AND state NOT IN
                ('ENDED','DECLINED','EXPIRED','ERROR')
           LIMIT 1 FOR UPDATE""",
        (issue.name,)
    ):
        return {"state": "remote_session_open"}


    old_user = mission.technician

    latest = frappe.db.sql(
        """SELECT name
           FROM `tabSS97 Technician Mission`
           WHERE ticket_name=%s
           ORDER BY creation DESC, name DESC
           LIMIT 1 FOR UPDATE""",
        (issue.name,)
    )
    if not latest or latest[0][0] != mission.name:
        return {"state": "manual_review"}

    if frappe.db.sql(
        """SELECT name FROM `tabToDo`
           WHERE reference_type='Issue'
             AND reference_name=%s
             AND status='Open'
           LIMIT 1 FOR UPDATE""",
        (issue.name,)
    ):
        return {"state": "manual_review"}

    if frappe.db.sql(
        """SELECT name
           FROM `tabSS97 Ticket Bridge Event`
           WHERE issue=%s AND action='assign'
             AND revoked=0 LIMIT 1 FOR UPDATE""",
        (issue.name,)
    ):
        return {"state": "manual_review"}

    if not frappe.db.exists(
        "SS97 Ticket Bridge Event",
        {
            "issue": issue.name,
            "technician": old_user,
            "action": "assign",
            "revoked": 1
        }
    ):
        return {"state": "manual_review"}

    if issue.get("ss97_technician"):
        return {"state": "manual_review"}

    excluded = {m.technician for m in previous}

    candidates = [
        u for u in routes[issue.name]
        if u not in excluded
    ]

    eligible = auto_dispatch.eligible_multitrack(
        issue, candidates
    )

    if not eligible:
        return {"state": "no_eligible_technician"}

    selected = eligible[0]["user"]

    try:
        amount = fee_eur(
            str(mission.offered_fee_eur)
        )

        auth = (
            reference(authorization_reference)
            if track in SENSITIVE_TRACKS else ""
        )

    except ValueError as exc:
        frappe.throw(str(exc), frappe.PermissionError)

    if (
        track in SENSITIVE_TRACKS
        and auth == mission.authorization_reference
    ):
        frappe.throw(
            "Nouvelle autorisation sensible requise.",
            frappe.PermissionError
        )

    point = "ss97_reassign_" + uuid4().hex

    frappe.db.savepoint(point)

    try:
        request_id = "reassign-" + hashlib.sha256(
            f"{mission.name}:{selected}".encode()
        ).hexdigest()

        api.assign_ticket(
            issue.name, selected, request_id
        )

        if not policy.assigned(issue.name, selected):
            frappe.throw(
                "Nouvelle affectation non confirmee.",
                frappe.PermissionError
            )

        new_mission = tech.offer_mission(
            issue.name,
            selected,
            amount,
            mission.route_instructions,
            auth
        )

        return {
            "state": "reassigned",
            "mission": new_mission,
            "technician": selected
        }

    except Exception:
        frappe.db.rollback(save_point=point)
        raise
