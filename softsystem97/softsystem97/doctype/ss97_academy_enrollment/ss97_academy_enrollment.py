"""Student enrollment: separate from technician recruitment and payments."""
import hashlib

import frappe
from frappe.model.document import Document

DOCTYPE = "SS97 Academy Enrollment"
LANGUAGES = frozenset(("fr", "en", "es", "ht"))
TRACKS = {
    "N2": ("Informatique généraliste", "IT support", "Soporte informático", "Sipò enfòmatik"),
    "N3": ("Informatique bancaire", "Banking IT", "Informática bancaria", "Enfòmatik bankè"),
    "N4": ("Cybersécurité", "Cybersecurity", "Ciberseguridad", "Sekirite enfòmatik"),
}


# Public launch prices in EUR cents, distinct from technician compensation.
# Checkout remains disabled until the commercial course and payment gate pass review.
COURSE_PRICES_MINOR = {"N2": 14900, "N3": 29900, "N4": 49900}


class SS97AcademyEnrollment(Document):
    pass


def _student():
    user = frappe.session.user
    if not user or user in ("Guest", "Administrator") or not frappe.db.get_value("User", user, "enabled"):
        frappe.throw("Compte apprenant actif requis.", frappe.PermissionError)
    return user


def _require_schema():
    if not frappe.db.table_exists(DOCTYPE):
        frappe.throw("Les inscriptions Academy ne sont pas encore installées.", frappe.ValidationError)


def enrollment_key(user, track):
    if not isinstance(track, str) or track not in TRACKS:
        raise ValueError("Formation inconnue.")
    return hashlib.sha256((user + "\x00" + track).encode("utf-8")).hexdigest()


def _commercial_ready(track):
    config = frappe.conf.get("ss97_academy") or {}
    courses = config.get("courses") if isinstance(config, dict) else None
    course = courses.get(track) if isinstance(courses, dict) else None
    return bool(isinstance(config, dict) and config.get("payments_enabled") is True
                and isinstance(course, dict) and course.get("ready") is True
                and isinstance(course.get("item_code"), str) and course["item_code"])


@frappe.whitelist(allow_guest=True, methods=["GET"])
def public_catalog():
    return [{"track": code, "labels": dict(zip(("fr", "en", "es", "ht"), labels)),
             "price_eur": COURSE_PRICES_MINOR[code] / 100, "checkout_enabled": _commercial_ready(code)}
            for code, labels in TRACKS.items()]


@frappe.whitelist(methods=["GET"])
def my_profile():
    user = _student()
    _require_schema()
    return {"full_name": frappe.db.get_value("User", user, "full_name") or "",
            "enrollments": frappe.get_all(DOCTYPE, filters={"student_user": user},
                fields=["track", "state", "preferred_language", "sales_invoice", "validated_on"],
                order_by="creation asc", limit_page_length=3)}


@frappe.whitelist(methods=["POST"])
def enroll(track, language="fr"):
    user = _student()
    _require_schema()
    if not isinstance(language, str) or language not in LANGUAGES:
        frappe.throw("Langue non prise en charge.", frappe.ValidationError)
    try:
        key = enrollment_key(user, track)
    except ValueError as error:
        frappe.throw(str(error), frappe.ValidationError)
    # Serialize enrollment creation for this authenticated user.
    if not frappe.db.sql("SELECT name FROM tabUser WHERE name=%s FOR UPDATE", (user,)):
        frappe.throw("Compte inaccessible.", frappe.PermissionError)
    row = frappe.db.get_value(DOCTYPE, key, ["student_user", "track", "state",
        "preferred_language"], as_dict=True)
    if row:
        if row.student_user != user or row.track != track:
            frappe.throw("Inscription inaccessible.", frappe.PermissionError)
        return {"track": row.track, "state": row.state, "preferred_language": row.preferred_language}
    row = frappe.get_doc({"doctype": DOCTYPE, "student_track_key": key,
        "student_user": user, "track": track, "state": "PENDING_PAYMENT",
        "preferred_language": language, "price_minor": COURSE_PRICES_MINOR[track]}).insert(ignore_permissions=True)
    # This is a registration request only. No payment or permission grant.
    return {"track": row.track, "state": row.state, "preferred_language": row.preferred_language}
