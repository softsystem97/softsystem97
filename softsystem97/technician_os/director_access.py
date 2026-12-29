"""Director L2 mandates never substitute for a contract or trigger settlement."""
import frappe


def valid(profile, actor):
    return bool(profile and actor and actor not in ("Administrator", "Guest")
        and profile.candidate_user == actor and profile.track == "L2"
        and profile.engagement == "DIRECTOR" and profile.state == "ACTIVE"
        and profile.source_exam and profile.source_application
        and profile.verification_reference and profile.director_mandate
        and all(x and x not in ("Administrator", "Guest", actor)
                for x in (profile.documents_validated_by, profile.activated_by)))


def authorized(profile):
    from . import api, director
    if not profile or not valid(profile, profile.candidate_user):
        return False
    reviewer = profile.activated_by
    if not frappe.db.get_value("User", profile.documents_validated_by, "enabled") or "System Manager" not in frappe.get_roles(profile.documents_validated_by):
        return False
    if not frappe.db.get_value("User", reviewer, "enabled") or "System Manager" not in frappe.get_roles(reviewer):
        return False
    user = profile.candidate_user
    return (director.eligible(frappe.get_doc("SS97 Technician Application",profile.source_application),
        frappe.get_doc("SS97 Exam Result",profile.source_exam), frappe.get_doc("User",user),
        frappe.get_roles(user),reviewer) and api._documents_verified(profile))


@frappe.whitelist(methods=["POST"])
def mandate(profile_id, decision, evidence):
    from . import api
    api._enabled()
    reviewer = api._manager()
    if reviewer in ("Administrator", "Guest") or decision not in ("AUTHORIZE","SUSPEND"):
        frappe.throw("Décision nominative requise.", frappe.PermissionError)
    if not isinstance(profile_id,str) or not profile_id or len(profile_id)>140:
        frappe.throw("Profil requis.", frappe.PermissionError)
    p = api._profile_by_id(profile_id, lock=True)
    if (not p or p.track!="L2" or p.engagement!="DIRECTOR" or reviewer==p.candidate_user
            or p.state!=("DOCUMENTS_VALIDATED" if decision=="AUTHORIZE" else "ACTIVE")):
        frappe.throw("Dossier incompatible.", frappe.PermissionError)
    p.check_permission("read")
    try:
        proof = api.reference(evidence, "Justificatif de décision")
    except ValueError as exc:
        frappe.throw(str(exc), frappe.PermissionError)
    if decision=="AUTHORIZE":
        p.activated_by=reviewer
        p.director_mandate=proof
        p.state="ACTIVE"
        if not authorized(p):
            frappe.throw("Contrôle des habilitations refusé.", frappe.PermissionError)
    else:
        p.state="SUSPENDED"
        p.director_suspension_reason = proof
        p.director_suspended_by = reviewer
    p.save(ignore_permissions=True)
    api._log("PROFILE",p.name,p.state,reviewer)
    return {"state":p.state}

