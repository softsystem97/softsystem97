"""Independent Academy learning service. Private content and assessment state."""
import json

import frappe

from .billing import require_course_access, _row
from .ss97_academy_enrollment import DOCTYPE, LANGUAGES, _student, TRACKS
from .curriculum_fr import LESSONS_FR


def _lessons(track, language):
    # Course content is private, maintained by authorized administrators.
    config = frappe.conf.get("ss97_academy") or {}
    courses = config.get("courses", {}) if isinstance(config, dict) else {}
    course = courses.get(track, {}) if isinstance(courses, dict) else {}
    translations = course.get("lessons", {}) if isinstance(course, dict) else {}
    lessons = translations.get(language) if isinstance(translations, dict) else None
    if not isinstance(lessons, list) or not 1 <= len(lessons) <= 100:
        frappe.throw("Contenu pédagogique non publié dans cette langue.", frappe.ValidationError)
    ids = set()
    for lesson in lessons:
        if (not isinstance(lesson, dict)
                or not isinstance(lesson.get("id"), str) or not 1 <= len(lesson["id"]) <= 80
                or lesson["id"] in ids
                or not isinstance(lesson.get("title"), str) or not lesson["title"].strip()
                or not isinstance(lesson.get("body"), str) or not lesson["body"].strip()
                or not isinstance(lesson.get("question"), str) or not lesson["question"].strip()
                or not isinstance(lesson.get("options"), list)
                or not 2 <= len(lesson["options"]) <= 6
                or not all(isinstance(o, str) and o.strip() for o in lesson["options"])
                or len(set(lesson["options"])) != len(lesson["options"])
                or type(lesson.get("correct")) is not int
                or not 0 <= lesson["correct"] < len(lesson["options"])):
            frappe.throw("Contenu pédagogique invalide.", frappe.ValidationError)
        ids.add(lesson["id"])
    return lessons


def _language(language):
    if not isinstance(language, str) or language not in LANGUAGES:
        frappe.throw("Langue inconnue.", frappe.ValidationError)


def _progress(row, language):
    raw = frappe.db.get_value(DOCTYPE, row.name, "progress_json")
    try:
        data = json.loads(raw or "{}")
        if not isinstance(data, dict):
            raise ValueError
        completed = data.get(language, [])
        if not isinstance(completed, list) or not all(isinstance(x, str) for x in completed):
            raise ValueError
    except (ValueError, TypeError):
        frappe.throw("Progression à vérifier par SS97.", frappe.ValidationError)
    return data, set(completed)


@frappe.whitelist(allow_guest=True, methods=["GET"])
def public_preview(track):
    """One free French introductory lesson, independent of paid-course access."""
    if not isinstance(track, str) or track not in TRACKS or track not in LESSONS_FR:
        frappe.throw("Formation inconnue.", frappe.ValidationError)
    lesson = LESSONS_FR[track][0]
    return {"track": track, "language": "fr", "title": lesson["title"], "body": lesson["body"]}


@frappe.whitelist(methods=["GET"])
def my_course(track, language="fr"):
    _language(language)
    row = require_course_access(track)
    lessons = _lessons(track, language)
    _, completed = _progress(row, language)
    return {"track": track, "language": language, "lessons": [
        {**{key: lesson[key] for key in ("id", "title", "body", "question", "options")},
         "completed": lesson["id"] in completed} for lesson in lessons]}


@frappe.whitelist(methods=["POST"])
def submit_lesson(track, lesson_id, answer, language="fr"):
    _language(language)
    user = _student()
    row = _row(user, track, lock=True)
    require_course_access(track)
    lessons = _lessons(track, language)
    lesson = next((l for l in lessons if l["id"] == lesson_id), None)
    if isinstance(answer, str) and answer in ("0", "1", "2", "3", "4", "5"):
        answer = int(answer)
    if not lesson or type(answer) is not int or not 0 <= answer < len(lesson["options"]):
        frappe.throw("Réponse ou leçon invalide.", frappe.ValidationError)
    data, completed = _progress(row, language)
    correct = answer == lesson["correct"]
    if correct:
        completed.add(lesson_id)
        data[language] = sorted(completed)
        frappe.db.set_value(DOCTYPE, row.name, "progress_json", json.dumps(data, ensure_ascii=False))
    required = {l["id"] for l in lessons}
    return {"correct": correct, "completed": len(required & completed), "total": len(required)}


def completion_verified(row, language):
    _language(language)
    lessons = _lessons(row.track, language)
    _, completed = _progress(row, language)
    return all(lesson["id"] in completed for lesson in lessons)
