"""Private attachments for the existing candidate documents Web Form."""

import re
from pathlib import PurePath

import frappe

from .validation import inspect_document_bytes


APPLICATION = "SS97 Technician Application"
FORM = "documents-candidat-ss97"
DOCUMENT_TYPES = {".pdf": "pdf", ".jpg": "jpg", ".jpeg": "jpg", ".png": "png"}
MAX_BYTES = 8 * 1024 * 1024


def _candidate_application(user):
    if not user or user == "Guest" or not frappe.db.get_value("User", user, "enabled"):
        return None
    names = frappe.get_all(
        APPLICATION, filters={"portal_user": user}, pluck="name", limit_page_length=2
    )
    if len(names) == 1 and re.fullmatch(r"SS97-TECH-\d{1,12}", names[0]):
        return names[0]
    return None


@frappe.whitelist(allow_guest=True, methods=["GET"])
def my_document_form():
    """Resolve the candidate's existing edit page without accepting an identity."""
    application = _candidate_application(frappe.session.user)
    if application:
        form = frappe.get_doc("Web Form", FORM)
        if (
            form.published
            and form.allow_edit
            and form.has_web_form_permission(APPLICATION, application, "write")
        ):
            return f"/ss97-tech-documents/{application}/edit"
    return None


@frappe.whitelist(methods=["POST"])
def upload_candidate_document():
    """Frappe's File Uploader supplies the bytes through its native upload handler."""
    application = _candidate_application(frappe.session.user)
    if not application or frappe.form_dict.get("docname") or frappe.form_dict.get("doctype"):
        frappe.throw("Le dépôt est réservé à votre dossier candidat.", frappe.PermissionError)
    form = frappe.get_doc("Web Form", FORM)
    if not form.published or not form.allow_edit or not form.has_web_form_permission(
        APPLICATION, application, "write"
    ):
        frappe.throw("Votre dossier candidat ne peut pas recevoir de pièces.", frappe.PermissionError)

    filename = getattr(frappe.local, "uploaded_filename", None)
    content = getattr(frappe.local, "uploaded_file", None)
    if (
        not isinstance(filename, str)
        or not 1 <= len(filename) <= 180
        or re.search(r"[/\\,\x00-\x1f\x7f]", filename)
        or not isinstance(content, bytes)
        or not 0 < len(content) <= MAX_BYTES
    ):
        frappe.throw("Sélectionnez un fichier local valide de 8 Mo maximum.")
    try:
        expected = DOCUMENT_TYPES.get(PurePath(filename).suffix.lower())
        if not expected or inspect_document_bytes(content)[0] != expected:
            raise ValueError("Format incorrect.")
    except ValueError:
        frappe.throw("Fichier illisible ou format incorrect. Formats acceptés : PDF, JPG et PNG.")

    file = frappe.get_doc({
        "doctype": "File",
        "file_name": filename,
        "is_private": 1,
        "attached_to_doctype": APPLICATION,
        "attached_to_name": application,
        "content": content,
    })
    # The authorization above is specific to this candidate and this attachment.
    # Candidate roles receive no general File creation permission.
    file.insert(ignore_permissions=True)
    return {"file_url": file.file_url}
