import frappe


def get_context(context):
    context.no_cache = 1
    context.title = "SS97 Academy"
    context.is_guest = frappe.session.user == "Guest"
    from softsystem97.softsystem97.doctype.ss97_academy_enrollment.ss97_academy_enrollment import public_catalog
    from softsystem97.softsystem97.doctype.ss97_academy_enrollment.curriculum_fr import LESSONS_FR
    context.course_catalog = public_catalog()
    context.course_previews = {
        track: lessons[0] for track, lessons in LESSONS_FR.items() if lessons
    }
