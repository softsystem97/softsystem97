"""Link a legacy director's recruitment record for review only. No entitlements."""
from uuid import uuid4

import frappe
from frappe.utils import now_datetime
from . import api
from .rules import exact_track_role


def eligible(record, exam, user, roles, actor):
    email = (record.email_id or "").strip().casefold()
    return bool(
        email and user.enabled and user.user_type == "System User"
        and user.name not in (actor, "Guest", "Administrator")
        and email == (user.email or "").strip().casefold()
        and email == (exam.email or "").strip().casefold()
        and record.technician_active and record.docstatus != 2 and exam.docstatus != 2
        and record.technician_type == exam.technician_type == "Standard"
        and record.exam_result == exam.name and exam.application == record.name
        and record.technical_test_decision == exam.status == "Réussi"
        and exact_track_role(roles, "L2")
    )


def refuse():
    frappe.throw("Dossier N2 incompatible ou déjà rattaché à un autre profil.", frappe.PermissionError)


@frappe.whitelist(methods=["POST"])
def register(application):
    api._enabled()
    actor = api._manager()
    if not isinstance(application, str) or not 1 <= len(application) <= 140:
        refuse()
    record = frappe.get_doc("SS97 Technician Application", application, for_update=True)
    record.check_permission("read")
    if not record.exam_result or not record.email_id:
        refuse()
    exam = frappe.get_doc("SS97 Exam Result", record.exam_result, for_update=True)
    exam.check_permission("read")
    name = frappe.db.get_value("User", {"email": record.email_id.strip()}, "name")
    if not name:
        refuse()
    api._lock_candidate_account(name)
    user = frappe.get_doc("User", name, for_update=True)
    user.check_permission("read")
    if not eligible(record, exam, user, frappe.get_roles(name), actor):
        refuse()
    existing = api._profile_for_user(name, lock=True)
    if existing:
        if (existing.engagement == "DIRECTOR" and existing.track == "L2"
                and existing.source_application == record.name and existing.source_exam == exam.name):
            return existing.name
        refuse()
    if frappe.db.exists(api.PROFILE, {"source_application": record.name}):
        refuse()
    profile = frappe.get_doc({
        "doctype": api.PROFILE, "profile_id": str(uuid4()), "candidate_user": name,
        "track": "L2", "engagement": "DIRECTOR", "state": "APPLIED",
        "source_application": record.name, "source_exam": exam.name,
        "applied_at": now_datetime(),
    }).insert(ignore_permissions=True)
    api._log("PROFILE", profile.name, "APPLIED", actor)
    return profile.name

@frappe.whitelist(methods=["POST"])
def submit_for_review(application):
    """Submit for manual review only. Never grant a role or approve evidence."""
    name = register(application)
    profile = api._profile_by_id(name, lock=True)
    actor = api._manager()
    if (profile.engagement != "DIRECTOR" or profile.track != "L2"
            or profile.candidate_user == actor or profile.source_application != application):
        refuse()
    if profile.state == "APPLIED":
        profile.state = "IN_REVIEW"
        profile.save(ignore_permissions=True)
        api._log("PROFILE", profile.name, "IN_REVIEW", actor)
    return {"name": profile.name, "state": profile.state, "exam": profile.source_exam,
            "application": profile.source_application}



@frappe.whitelist(methods=["POST"])
def review_evidence(application, exam_id, profile_id, decision, evidence_reference=""):
    """Human evidence review only, never activation or a contract."""
    from .rules import next_profile_state

    api._enabled()
    reviewer = api._manager()
    if reviewer in ("Guest", "Administrator") or decision not in ("EXAM_VALIDATED", "DOCUMENTS_VALIDATED"):
        refuse()
    if not all(isinstance(s, str) and 0 < len(s) <= 140 for s in (application, exam_id, profile_id)):
        refuse()
    record = frappe.get_doc("SS97 Technician Application", application, for_update=True)
    record.check_permission("read")
    if record.exam_result != exam_id or not record.email_id:
        refuse()
    exam = frappe.get_doc("SS97 Exam Result", exam_id, for_update=True)
    exam.check_permission("read")
    name = frappe.db.get_value("User", {"email": record.email_id.strip()}, "name")
    if not name or name == reviewer:
        refuse()
    api._lock_candidate_account(name)
    user = frappe.get_doc("User", name, for_update=True)
    user.check_permission("read")
    profile = api._profile_for_user(name, lock=True)
    if (not profile or profile.name != profile_id or profile.candidate_user != name
            or profile.engagement != "DIRECTOR" or profile.track != "L2"
            or profile.source_application != record.name or profile.source_exam != exam.name
            or not eligible(record, exam, user, frappe.get_roles(name), reviewer)
            or not next_profile_state(profile.state, decision)):
        refuse()
    if decision == "DOCUMENTS_VALIDATED":
        if not api._documents_verified(profile):
            frappe.throw("Les pièces privées exigées doivent être vérifiées.", frappe.PermissionError)
        try:
            proof = api.reference(evidence_reference, "Preuve de vérification")
        except ValueError as exc:
            frappe.throw(str(exc), frappe.PermissionError)
        profile.verification_reference = proof
        profile.documents_validated_by = reviewer
    profile.state = decision
    profile.save(ignore_permissions=True)
    api._log("PROFILE", profile.name, decision, reviewer)
    return {"name": profile.name, "state": profile.state}


@frappe.whitelist(methods=["POST"])
def submit_exam_record():
    """Candidate submits their own passed examination for independent review."""
    from html import escape
    from frappe.utils.pdf import get_pdf
    api._enabled()
    actor = api._user()
    profile = api._profile_for_user(actor, lock=True)
    if (not profile or profile.candidate_user != actor or profile.track != "L2"
            or profile.engagement != "DIRECTOR" or profile.state not in ("IN_REVIEW","EXAM_VALIDATED")
            or not profile.source_application or not profile.source_exam):
        refuse()
    record = frappe.get_doc("SS97 Technician Application",profile.source_application)
    exam = frappe.get_doc("SS97 Exam Result",profile.source_exam)
    user = frappe.get_doc("User", actor)
    # This is a submission only. No reviewer is acting or granting rights here.
    if not eligible(record,exam,user,frappe.get_roles(actor),None):
        refuse()
    html = ("<h1>Soft System 97</h1><h2>Relevé interne N2</h2>"
            "<p>Candidature " + escape(record.name) + "</p><p>Examen " + escape(exam.name)
            + " · Standard · Réussi</p><p>À contrôler. Ce relevé ne vaut ni diplôme officiel "
            "ni autorisation d’intervention.</p>")
    pdf = get_pdf(html)
    file = frappe.get_doc({"doctype":"File","file_name":"Releve_N2_" + exam.name + ".pdf",
                           "is_private":1,"content":pdf}).insert()
    return api.submit_private_document("DIPLOMA",file.name)
