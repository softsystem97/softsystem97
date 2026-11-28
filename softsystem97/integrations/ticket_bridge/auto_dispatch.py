"""Affectation automatique SS97 apres paiement verifie."""

import hashlib
import frappe

from . import api, policy, historical, payment_gate


def eligible_technicians(candidates):

    config = policy.settings()
    role = config["technician_role"]

    lab = (
        frappe.local.site == "audit.n2.localhost"
        and frappe.conf.get("allow_tests") is True
        and frappe.conf.get("ss97_stripe_test_site") is True
        and frappe.conf.get("PAYMENTS_LIVE_ENABLED") == 0
    )

    if role != "SS97 Technicien N2":
        if not (lab and role == "SS97 Technician"):
            frappe.throw("Role N2 officiel requis.")

    if not isinstance(candidates, (list, tuple)):
        frappe.throw("Liste de techniciens requise.")

    eligible = []

    for user in sorted(set(candidates)):

        if user in ("Administrator", "Guest"):
            continue

        if not frappe.db.get_value(
            "User", user, "enabled"
        ):
            continue

        if role not in frappe.get_roles(user):
            continue

        try:
            policy.technician(user)
        except frappe.PermissionError:
            continue

        workload = frappe.db.count(
            "ToDo",
            {
                "allocated_to": user,
                "reference_type": "Issue",
                "status": "Open"
            }
        )

        eligible.append({
            "user": user,
            "workload": workload
        })

    return sorted(
        eligible,
        key=lambda item: (
            item["workload"],
            item["user"]
        )
    )


def dispatch_paid_ticket(issue_name, candidates):

    policy.dispatcher()

    config = policy.settings()


    if config.get("multi_track_enabled") is True:
        return dispatch_multitrack(issue_name, candidates)

    if not historical.enabled():
        frappe.throw(
            "Integration historique requise.",
            frappe.PermissionError
        )

    if config.get("enforce_paid_interventions") is not True:
        frappe.throw(
            "Controle des paiements obligatoire.",
            frappe.PermissionError
        )

    issue = api._issue(issue_name, lock=True)

    issue.check_permission("write")

    if issue.status == "Closed":
        return {"state": "closed"}

    if not payment_gate.issue_has_verified_stripe_payment(
        issue.name
    ):
        return {"state": "waiting_payment"}

    current = issue.get("ss97_technician")

    if current:

        if policy.assigned(issue.name, current):
            return {
                "state": "already_assigned",
                "technician": current
            }

        return {"state": "manual_review"}

    if frappe.db.exists("ToDo", {
        "reference_type": "Issue",
        "reference_name": issue.name,
        "status": "Open"
    }):
        return {"state": "manual_review"}

    if issue.status != "Open":
        return {"state": "manual_review"}

    eligible = eligible_technicians(candidates)

    if not eligible:
        return {"state": "no_eligible_technician"}

    selected = eligible[0]["user"]

    request_id = "auto-n2-" + hashlib.sha256(
        f"{issue.name}:{selected}".encode()
    ).hexdigest()

    result = api.assign_ticket(
        issue.name,
        selected,
        request_id
    )

    if not policy.assigned(issue.name, selected):
        frappe.throw(
            "Affectation non confirmee.",
            frappe.PermissionError
        )

    return {
        "state": "assigned",
        "ticket": issue.name,
        "technician": selected,
        "previous_workload": eligible[0]["workload"],
        "result": result
    }


def eligible_multitrack(issue, candidates):
    from softsystem97.technician_os.rules import TRACKS

    track = issue.get("ss97_required_track")

    if track not in TRACKS:
        return []

    if not isinstance(candidates, (list, tuple)):
        frappe.throw("Liste de techniciens invalide.")

    if len(candidates) > 100 or any(
        not isinstance(u, str) or not u
        for u in candidates
    ):
        frappe.throw("Candidats invalides.")

    eligible = []

    for user in sorted(set(candidates)):

        if user in ("Administrator", "Guest"):
            continue

        try:
            policy.require_ticket_track(issue, user)
        except frappe.PermissionError:
            continue

        workload = frappe.db.count(
            "ToDo",
            {
                "allocated_to": user,
                "reference_type": "Issue",
                "status": "Open"
            }
        )

        eligible.append({
            "user": user,
            "workload": workload
        })

    return sorted(
        eligible,
        key=lambda item: (
            item["workload"], item["user"]
        )
    )


def dispatch_multitrack(issue_name, candidates):
    from softsystem97.technician_os.rules import TRACKS

    policy.dispatcher()
    config = policy.settings()

    if config.get("auto_dispatch_enabled") is not True:
        return {"state": "disabled"}

    if config.get("multi_track_enabled") is not True:
        return {"state": "disabled"}

    if historical.enabled():
        frappe.throw(
            "Migration historique requise.",
            frappe.PermissionError
        )

    if config.get("enforce_paid_interventions") is not True:
        frappe.throw(
            "Paiement obligatoire.",
            frappe.PermissionError
        )

    issue = api._issue(issue_name, lock=True)
    issue.check_permission("write")

    if issue.status == "Closed":
        return {"state": "closed"}

    if issue.get("ss97_required_track") not in TRACKS:
        return {"state": "waiting_classification"}

    if not payment_gate.issue_has_verified_stripe_payment(
        issue.name
    ):
        return {"state": "waiting_payment"}

    assigned_users = [
        row[0] for row in frappe.db.sql(
            """SELECT allocated_to FROM `tabToDo`
               WHERE reference_type='Issue'
                 AND reference_name=%s
                 AND status='Open'
               FOR UPDATE""",
            (issue.name,)
        )
    ]

    assigned_users = set(assigned_users)

    if assigned_users:

        if len(assigned_users) == 1:

            user = next(iter(assigned_users))

            if (
                policy.assigned(issue.name, user)
                and issue.get("ss97_technician") in (
                    None, "", user
                )
            ):
                try:
                    policy.require_ticket_track(issue, user)
                except frappe.PermissionError:
                    return {"state": "manual_review"}

                return {
                    "state": "already_assigned",
                    "technician": user
                }

        return {"state": "manual_review"}

    if issue.get("ss97_technician"):
        return {"state": "manual_review"}

    if frappe.db.exists(
        "SS97 Ticket Bridge Event",
        {"issue": issue.name, "action": "assign"}
    ):
        return {"state": "manual_review"}

    if issue.status != "Open":
        return {"state": "manual_review"}

    eligible = eligible_multitrack(issue, candidates)

    if not eligible:
        return {"state": "no_eligible_technician"}

    selected = eligible[0]["user"]

    request_id = "auto-ss97-" + hashlib.sha256(
        f"{issue.name}:{selected}".encode()
    ).hexdigest()

    result = api.assign_ticket(
        issue.name, selected, request_id
    )

    if not policy.assigned(issue.name, selected):
        frappe.throw(
            "Affectation non confirmee.",
            frappe.PermissionError
        )

    return {
        "state": "assigned",
        "ticket": issue.name,
        "technician": selected,
        "previous_workload": eligible[0]["workload"],
        "result": result
    }
