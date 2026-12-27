"""Manager actions. Frappe commits successful POSTs and rolls back exceptions."""
import frappe
from . import api

N2 = "SS97 Technicien N2"
WRITER = "ss97-ticket-service@example.invalid"


def _require(ok):
    if not ok:
        frappe.throw("Conditions d’habilitation SS97 non remplies.", frappe.PermissionError)


@frappe.whitelist(methods=["POST"])
def prepare_writer():
    api._manager()
    cfg = frappe.conf.get("ss97_ticket_bridge")
    _require(isinstance(cfg, dict) and cfg.get("enabled") is False
             and cfg.get("writer_user") == WRITER and cfg.get("technician_role") == N2
             and cfg.get("profile_required") is True)
    _require(frappe.db.exists("Role", {"name": "Support Team", "disabled": 0}))
    _require(not frappe.db.exists("User", WRITER))
    writer = frappe.get_doc({
        "doctype": "User", "email": WRITER, "first_name": "SS97 Ticket Service",
        "user_type": "System User", "enabled": 1, "send_welcome_email": 0,
        "roles": [{"role": "Support Team"}],
    }).insert()
    _require(writer.name == WRITER and writer.user_type == "System User" and writer.enabled)
    roles = set(frappe.get_roles(WRITER)) - {"All", "Guest", "Desk User"}
    _require(roles == {"Support Team"})
    return {"created": True}


@frappe.whitelist(methods=["POST"])
def activate_n2(profile_id):
    api._enabled()
    reviewer = api._manager()
    profile = api._profile_by_id(profile_id, lock=True)
    user = profile.candidate_user
    _require(user and user not in {reviewer, WRITER, "Administrator", "Guest"})
    _require(profile.state == "CONTRACT_SIGNED" and profile.track == "L2"
             and profile.engagement == "FREELANCE" and profile.verification_reference
             and profile.contract_reference and profile.contract_signed_at
             and profile.documents_validated_by and api._documents_verified(profile))
    account = frappe.get_doc("User", user, for_update=True)
    _require(account.enabled and account.user_type == "Website User")
    _require(frappe.db.count(api.PROFILE, {"candidate_user": user}) == 1)
    _require(frappe.db.exists(api.EXAM_ATTEMPT, {
        "candidate_user": user, "track": "L2", "state": "PASSED"}))
    _require(frappe.db.exists("Role", {"name": N2, "disabled": 0, "desk_access": 0}))
    roles = set(frappe.get_roles(user))
    _require(roles <= api.SAFE_CANDIDATE_ROLES | {N2})
    if N2 not in roles:
        account.append("roles", {"role": N2})
        account.save()
        frappe.clear_cache(user=user)
        _require(account.user_type == "Website User")
    _require(set(frappe.get_roles(user)) <= api.SAFE_CANDIDATE_ROLES | {N2})
    # Preserve the existing transition, evidence checks, audit and notice.
    # Never catch exceptions or commit between role assignment and review.
    return api.review_profile(profile_id, "ACTIVE")
