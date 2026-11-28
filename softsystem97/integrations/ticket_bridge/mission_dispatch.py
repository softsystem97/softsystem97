"""Attribution et offre de mission sous controle administratif."""

from decimal import Decimal
from uuid import uuid4

import frappe

from . import api, policy, auto_dispatch, dispatch_scheduler
from softsystem97.technician_os import api as tech
from softsystem97.technician_os.rules import (
    TRACKS, SENSITIVE_TRACKS, fee_eur, short_note, reference
)


@frappe.whitelist(methods=["POST"])
def dispatch_and_offer(
    issue_name,
    offered_fee_eur,
    route_instructions,
    authorization_reference=""
):
    policy.dispatcher()

    config = policy.settings()

    if config.get("multi_track_enabled") is not True:
        return {"state": "disabled"}

    if config.get("auto_dispatch_enabled") is not True:
        return {"state": "disabled"}

    routes = dispatch_scheduler.configuration()

    if issue_name not in routes:
        return {"state": "not_configured"}

    candidates = routes[issue_name]

    issue = api._issue(issue_name, lock=True)
    issue.check_permission("write")

    track = issue.get("ss97_required_track")

    if track not in TRACKS:
        return {"state": "waiting_classification"}

    try:
        amount = fee_eur(offered_fee_eur)
        instructions = short_note(route_instructions)

        authorization = (
            reference(authorization_reference)
            if track in SENSITIVE_TRACKS else ""
        )

    except ValueError as exc:
        frappe.throw(str(exc), frappe.PermissionError)

    existing = [
        row[0] for row in frappe.db.sql(
            """SELECT name
               FROM `tabSS97 Technician Mission`
               WHERE ticket_name=%s
               LIMIT 2 FOR UPDATE""",
            (issue.name,)
        )
    ]

    if len(existing) > 1:
        return {"state": "manual_review"}

    previous = (
        frappe.get_doc(tech.MISSION, existing[0])
        if existing else None
    )

    if previous and not policy.assigned(
        issue.name, previous.technician
    ):
        return {"state": "manual_review"}

    point = "ss97_" + uuid4().hex

    frappe.db.savepoint(point)

    try:
        assignment = auto_dispatch.dispatch_paid_ticket(
            issue.name, candidates
        )

        if assignment["state"] not in (
            "assigned", "already_assigned"
        ):
            return assignment

        user = assignment["technician"]

        if user not in candidates:
            return {"state": "manual_review"}

        policy.require_ticket_track(issue, user)

        if previous:

            if (
                previous.technician != user
                or previous.track != track
                or Decimal(str(previous.offered_fee_eur))
                   != Decimal(amount)
                or previous.route_instructions != instructions
                or (previous.authorization_reference or "")
                   != authorization
            ):
                return {"state": "manual_review"}

            return {
                "state": "existing_mission",
                "mission": tech._mission_view(previous)
            }

        mission = tech.offer_mission(
            issue.name,
            user,
            amount,
            instructions,
            authorization
        )

        return {
            "state": "mission_created",
            "mission": mission
        }

    except Exception:
        frappe.db.rollback(save_point=point)
        raise
