"""Private reference to an existing identity file. No copy, approval or access grant."""
from uuid import uuid4

import frappe
from frappe.utils import now_datetime, getdate
from . import api
from .documents import check_private_upload, check_document_content

APPLICATION = "SS97 Technician Application"


def validate_source(profile, record, user, info):
    if (not profile or not record or not info or not user or not user.enabled
            or profile.engagement != "DIRECTOR" or profile.track != "L2"
            or profile.candidate_user != user.name or not user.email
            or profile.source_application != record.name or record.docstatus == 2
            or not profile.source_exam or profile.source_exam != record.exam_result
            or (record.email_id or "").strip().casefold() != user.email.strip().casefold()
            or info.get("attached_to_doctype") != APPLICATION
            or info.get("attached_to_name") != record.name):
        raise ValueError("Origine de la pièce non confirmée.")
    rows = [r for r in record.documents if r.document_type == "Pièce d'identité"]
    if (len(rows) != 1 or rows[0].rejected or not rows[0].file
            or rows[0].file != info.get("file_url")
            or (rows[0].expiry_date and getdate(rows[0].expiry_date) < getdate())):
        raise ValueError("Pièce absente, ambiguë, rejetée ou expirée.")
    # Only the exact source attachment checked above is eligible.
    check_private_upload({k: v for k, v in info.items()
                          if k not in ("attached_to_doctype", "attached_to_name")}, user.name)


def recheck(document, candidate, info):
    if document.category != "IDENTITY" or not document.profile:
        raise ValueError("Catégorie incompatible.")
    profile = frappe.get_doc(api.PROFILE, document.profile)
    if not profile.source_application or profile.candidate_user != candidate:
        raise ValueError("Profil incompatible.")
    validate_source(profile, frappe.get_doc(APPLICATION, profile.source_application),
                    frappe.get_doc("User", candidate), info)


@frappe.whitelist(methods=["POST"])
def submit_existing_identity(application, profile_id):
    api._enabled()
    actor = api._manager()
    if not all(isinstance(s, str) and 0 < len(s) <= 140 for s in (application, profile_id)):
        frappe.throw("Dossier invalide.", frappe.PermissionError)
    record = frappe.get_doc(APPLICATION, application, for_update=True)
    record.check_permission("read")
    profile = api._profile_by_id(profile_id, lock=True)
    profile.check_permission("read")
    rows = [r for r in record.documents if r.document_type == "Pièce d'identité"]
    if (profile.source_application != record.name or profile.state not in ("IN_REVIEW", "EXAM_VALIDATED")
            or profile.engagement != "DIRECTOR" or profile.track != "L2"
            or len(rows) != 1 or not rows[0].file or frappe.db.exists(api.DOCUMENT,
                {"profile": profile.name, "category": "IDENTITY"})):
        frappe.throw("Dossier incompatible ou pièce déjà soumise.", frappe.PermissionError)
    files = frappe.get_all("File", filters={"file_url": rows[0].file},
                           pluck="name", limit_page_length=2)
    if len(files) != 1:
        frappe.throw("Fichier absent ou ambigu.", frappe.PermissionError)
    source = frappe.get_doc("File", files[0], for_update=True)
    source.check_permission("read")
    user = frappe.get_doc("User", profile.candidate_user)
    try:
        validate_source(profile, record, user, source.as_dict())
        check_document_content("IDENTITY", source.file_name, source.get_content())
    except ValueError as exc:
        frappe.throw(str(exc), frappe.PermissionError)
    frappe.get_doc({"doctype": api.DOCUMENT, "document_id": str(uuid4()),
                    "profile": profile.name, "candidate_user": user.name,
                    "category": "IDENTITY", "file": source.name, "state": "SUBMITTED",
                    "submitted_at": now_datetime()}).insert(ignore_permissions=True)
    api._log("PROFILE", profile.name, "DOCUMENT_IDENTITY_SUBMITTED", actor)
    return {"state": "SUBMITTED"}
