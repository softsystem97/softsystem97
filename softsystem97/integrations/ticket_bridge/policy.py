"""Fail-closed policy for the replacement bridge, not the unknown legacy portal."""
import frappe
from contextlib import contextmanager
from . import historical, issue_script_review, bridge_profile_gate

FORBIDDEN_ROLES = {'system manager', 'administrator', 'all', 'guest', 'customer', 'candidat ss97'}
TRANSITIONS = {
    'Open': ['Replied', 'On Hold', 'Resolved'],
    'Replied': ['On Hold', 'Resolved'],
    'On Hold': ['Replied', 'Resolved'],
    'Resolved': ['Closed'],
    'Closed': [],
}


@contextmanager
def native_issue_writer():
    """Honor ERPNext v16's staff-only Issue fields without granting Desk to clients.

    Call only after the bridge's actor, ownership and business checks. A separate
    configured Support Team account performs the native validated write.
    """
    actor = frappe.session.user
    writer = settings().get('writer_user')
    if (not writer or writer in ('Administrator', 'Guest')
            or not frappe.db.get_value('User', writer, 'enabled')
            or frappe.get_cached_value('User', writer, 'user_type') != 'System User'
            or 'Support Team' not in frappe.get_roles(writer)):
        frappe.throw('Utilisateur de service Support Team requis.', frappe.PermissionError)
    sid, data = frappe.session.get('sid'), frappe.session.get('data')
    form = frappe.local.form_dict
    try:
        frappe.set_user(writer)
        yield
    finally:
        frappe.set_user(actor)
        frappe.session.sid, frappe.session.data = sid, data
        frappe.local.form_dict = form


def settings():
    config = frappe.conf.get('ss97_ticket_bridge')
    if not isinstance(config, dict) or config.get('enabled') is not True:
        frappe.throw('Pont de développement désactivé.', frappe.PermissionError)
    if config.get('compatibility_confirmed') is not True:
        frappe.throw('Compatibilité non validée.', frappe.PermissionError)
    role = config.get('technician_role')
    if not isinstance(role, str) or not role.strip() or role.casefold() in FORBIDDEN_ROLES:
        frappe.throw('Rôle technicien non validé.', frappe.PermissionError)
    if not frappe.db.exists('Role', {'name': role, 'disabled': 0}):
        frappe.throw('Rôle technicien indisponible.', frappe.PermissionError)
    if not bridge_profile_gate.profile_flag_valid(role, config.get('profile_required')):
        frappe.throw('Pour N4, le profil CYBER actif est obligatoire ; configuration invalide.',
                     frappe.PermissionError)

    if config.get("multi_track_enabled") is True:
        from softsystem97.technician_os.rules import TRACK_ROLES
        if config.get("profile_required") is not True:
            frappe.throw("Profils obligatoires.",
                         frappe.PermissionError)
        if config.get("historical_integration") is not False:
            frappe.throw("Compatibilite historique a verifier.",
                         frappe.PermissionError)
        for specialty_role in TRACK_ROLES:
            if not frappe.db.exists("Role", {
                "name": specialty_role, "disabled": 0
            }):
                frappe.throw("Role specialise indisponible.",
                             frappe.PermissionError)

    if config.get("multi_track_enabled") is True:
        field = frappe.get_meta("Issue").get_field("ss97_required_track")
        if (
            not field
            or field.fieldtype != "Select"
            or set(filter(None, field.options.splitlines()))
               != {"L2", "BANK", "CYBER"}
            or not field.read_only
        ):
            frappe.throw(
                "Classification obligatoire indisponible.",
                frappe.PermissionError
            )
    approval_meta = frappe.get_meta('SS97 Ticket Bridge Event')
    if not all(approval_meta.has_field(field) for field in ['assignment', 'technician', 'revoked']):
        frappe.throw('Migration des approbations requise.', frappe.PermissionError)
    meta = frappe.get_meta('Issue')
    historical.validate_configuration(config, meta)
    if (not all(meta.has_field(field) for field in ['subject', 'description', 'raised_by', 'customer', 'status'])
            or meta.get_field('customer').options != 'Customer'
            or meta.get_field('status').fieldtype != 'Select'
            or set(meta.get_field('status').options.splitlines()) != set(TRANSITIONS)):
        frappe.throw('Modèle Issue incompatible.', frappe.PermissionError)
    if frappe.db.exists('Workflow', {'document_type': 'Issue', 'is_active': 1}):
        frappe.throw('Workflow Issue actif : adaptateur requis.', frappe.PermissionError)
    # Existing Issue scripts may coexist ONLY when their precise reviewed
    # revisions are pinned in the private site config. Unrecognized changes
    # stop every bridge operation before any ticket is modified.
    try:
        scripts = issue_script_review.inventory(frappe)
        approval = issue_script_review.approval_state(
            scripts, config.get('approved_issue_scripts'),
            config.get('issue_scripts_reviewed'),
            config.get('issue_scripts_review_reference'))
    except (ValueError, TypeError):
        frappe.throw('Inventaire des scripts Issue impossible : pont verrouillé.', frappe.PermissionError)
    if not approval['approved']:
        frappe.throw('Scripts Issue non vérifiés ou modifiés : pont verrouillé.', frappe.PermissionError)
    if config.get('email_enabled') is True and frappe.db.exists('Notification', {
            'document_type': 'Issue', 'enabled': 1, 'channel': 'Email'}):
        frappe.throw('Producteur e-mail Issue déjà actif : doublons à résoudre.', frappe.PermissionError)
    return config


def active_user(user=None):
    user = user or frappe.session.user
    if not user or user == 'Guest' or not frappe.db.get_value('User', user, 'enabled'):
        frappe.throw('Connexion active requise.', frappe.PermissionError)
    return user


def technician(user=None):
    config = settings()
    user = active_user(user)
    roles = frappe.get_roles(user)

    if config.get("multi_track_enabled") is True:
        from softsystem97.technician_os.rules import TRACKS, TRACK_ROLES

        selected = set(roles) & TRACK_ROLES

        if len(selected) != 1:
            frappe.throw("Role specialise exclusif requis.",
                         frappe.PermissionError)

        role = next(iter(selected))

        if not frappe.db.exists("Role", {
            "name": role, "disabled": 0
        }):
            frappe.throw("Role desactive.",
                         frappe.PermissionError)

        if not frappe.db.table_exists("SS97 Technician Profile"):
            frappe.throw("Profil indisponible.",
                         frappe.PermissionError)

        profiles = frappe.get_all(
            "SS97 Technician Profile",
            filters={"candidate_user": user},
            fields=["track", "state", "engagement"],
            limit_page_length=2
        )

        if len(profiles) != 1:
            frappe.throw("Profil unique requis.",
                         frappe.PermissionError)

        profile = profiles[0]
        if profile.engagement == "DIRECTOR":
            from softsystem97.technician_os import api
            full = api._profile_for_user(user)
            if (TRACKS["L2"]["role"] != role or not full or full.engagement!="DIRECTOR" or full.track!="L2"
                    or full.candidate_user!=user or not api._operator(full)):
                frappe.throw("Mandat N2 invalide.",frappe.PermissionError)
            return user

        if (
            profile.track not in TRACKS
            or TRACKS[profile.track]["role"] != role
            or profile.state != "ACTIVE"
            or profile.engagement != "FREELANCE"
        ):
            frappe.throw("Habilitation invalide.",
                         frappe.PermissionError)

        return user
    if config['technician_role'] not in roles:
        frappe.throw('Accès technicien refusé.', frappe.PermissionError)
    if config['technician_role'] == "SS97 Technicien N2":
        from .n2_profile_access import enforce
        enforce(user, roles)
    if config['technician_role'] == bridge_profile_gate.N4_ROLE:
        # The role alone is not a qualification.  Require the real
        # approved N4 profile at EVERY ticket access and assignment.
        if not frappe.db.table_exists('SS97 Technician Profile'):
            frappe.throw('Habilitation N4 indisponible.', frappe.PermissionError)
        profile = frappe.db.get_value(
            'SS97 Technician Profile', {'candidate_user': user},
            ['track', 'state', 'engagement'], as_dict=True)
        if not bridge_profile_gate.qualified_n4(profile, roles):
            frappe.throw('Habilitation N4 CYBER inactive ou révoquée.',
                         frappe.PermissionError)
    return user


def client_customer_for_user(user):
    """Pure authorization lookup shared by client access and future mail routing.

    No staff override, email fallback or exception/message side effect. A role
    revocation, disabled account/customer or ambiguous mapping must fail closed.
    """
    if (not user or user == 'Guest' or not frappe.db.get_value('User', user, 'enabled')
            or 'Customer' not in frappe.get_roles(user)
            or not frappe.db.exists('Role', {'name': 'Customer', 'disabled': 0})):
        return None
    links = set(frappe.get_all('Portal User', filters={
        'user': user, 'parenttype': 'Customer', 'parentfield': 'portal_users'}, pluck='parent'))
    if len(links) != 1:
        return None
    name = links.pop()
    return name if frappe.db.exists('Customer', {'name': name, 'disabled': 0}) else None


def customer():
    settings()
    user = active_user()
    if 'Customer' not in frappe.get_roles(user):
        frappe.throw('Accès client refusé.', frappe.PermissionError)
    name = client_customer_for_user(user)
    if not name:
        frappe.throw('Un lien Portal User unique vers un client actif est requis.', frappe.PermissionError)
    return user, name


def actor(audience):
    if audience == 'technician':
        return technician()
    if audience == 'client':
        return customer()[0]
    frappe.throw('Espace invalide.', frappe.PermissionError)


# A native ToDo alone is not an authorization: All/create and assignee/write
# allow users to create or retarget it. Only the admin-protected approval binds
# the exact ToDo ID, Issue and technician together.
APPROVED_ASSIGNMENT_QUERY = """FROM `tabToDo` t
    INNER JOIN `tabSS97 Ticket Bridge Event` e ON e.assignment = t.name
    WHERE t.reference_type = 'Issue' AND t.status = 'Open'
      AND e.action = 'assign' AND e.revoked = 0 AND e.issue = t.reference_name
      AND e.technician = t.allocated_to
      AND e.response_json IS NOT NULL AND e.response_json != ''"""


def assigned(name, user):
    return bool(frappe.db.sql('SELECT 1 ' + approved_assignment_query() +
        ' AND t.reference_name = %s AND t.allocated_to = %s LIMIT 1', (name, user)))


def approved_assignment_query():
    query = APPROVED_ASSIGNMENT_QUERY
    if historical.enabled():
        query += """ AND EXISTS (SELECT 1 FROM `tabIssue` historical_issue
            WHERE historical_issue.name = t.reference_name
              AND historical_issue.ss97_technician = t.allocated_to)"""

    config = frappe.conf.get("ss97_ticket_bridge") or {}
    if config.get("multi_track_enabled") is True:
        if not frappe.get_meta("Issue").has_field("ss97_required_track"):
            return query + " AND 1=0"

        query += """ AND EXISTS (
            SELECT 1 FROM `tabIssue` classified
            INNER JOIN `tabSS97 Technician Profile` profile
                ON profile.candidate_user = t.allocated_to
            WHERE classified.name = t.reference_name
                AND classified.ss97_required_track = profile.track
                AND profile.state = 'ACTIVE'
                AND (profile.engagement = 'FREELANCE' OR
                    (profile.engagement='DIRECTOR' AND profile.track='L2'
                     AND COALESCE(profile.source_application,'') != ''
                     AND COALESCE(profile.source_exam,'') != ''
                     AND COALESCE(profile.verification_reference,'') != ''
                     AND COALESCE(profile.director_mandate,'') != ''
                     AND profile.activated_by NOT IN ('Administrator','Guest',profile.candidate_user)
                     AND profile.documents_validated_by NOT IN ('Administrator','Guest',profile.candidate_user)))
                AND classified.ss97_required_track
                    IN ('L2', 'BANK', 'CYBER')
        )"""
    return query


def authorize(doc, audience):
    settings()
    if audience == 'technician':
        user = technician()
        allowed = assigned(doc.name, user)
    elif audience == 'client':
        user, client = customer()
        allowed = doc.raised_by == user and doc.customer == client
    else:
        frappe.throw('Espace invalide.', frappe.PermissionError)
    if not allowed:
        frappe.throw('Ticket inaccessible.', frappe.PermissionError)
    return user


def dispatcher():
    settings()
    active_user()
    frappe.only_for('System Manager')


def revoke_changed_assignment(doc, method=None):
    """Native lifecycle hook: invalidate only, including while the bridge is off.

    Assignees may edit their own ToDo via native APIs. An old approval must not
    resurrect when a cancelled/moved/deleted ToDo is reopened or recreated.
    No user permissions/ToDo behavior change; writes affect only prior approvals.
    """
    event_type = 'SS97 Ticket Bridge Event'
    if not frappe.db.table_exists(event_type):
        return
    if not frappe.get_meta(event_type).has_field('revoked'):
        return  # Existing installs must migrate before bridge APIs can be enabled.
    approvals = frappe.get_all(event_type, filters={
        'assignment': doc.name, 'action': 'assign', 'revoked': 0},
        fields=['name', 'issue', 'technician'])
    for approval in approvals:
        if (method == 'on_trash' or doc.status != 'Open' or doc.reference_type != 'Issue'
                or doc.reference_name != approval.issue or doc.allocated_to != approval.technician):
            # Scope is server-derived from the bound ToDo; this operation can only revoke.
            frappe.db.set_value(event_type, approval.name, 'revoked', 1, update_modified=False)


def require_sensitive_work(ticket, operation):
    from softsystem97.technician_os.rules import TRACKS

    user = technician()
    roles = set(frappe.get_roles(user))

    sensitive = {
        TRACKS["BANK"]["role"],
        TRACKS["CYBER"]["role"]
    }

    if not roles.intersection(sensitive):
        return

    if operation != "comment":
        frappe.throw(
            "Operation sensible verrouillee.",
            frappe.PermissionError
        )

    profiles = frappe.get_all(
        "SS97 Technician Profile",
        filters={
            "candidate_user": user,
            "state": "ACTIVE",
            "engagement": "FREELANCE"
        },
        fields=["track"],
        limit_page_length=2
    )

    if len(profiles) != 1:
        frappe.throw(
            "Habilitation sensible invalide.",
            frappe.PermissionError
        )

    missions = frappe.get_all(
        "SS97 Technician Mission",
        filters={
            "ticket_name": ticket.name,
            "customer": ticket.customer,
            "technician": user,
            "track": profiles[0].track,
            "state": "IN_PROGRESS"
        },
        fields=[
            "approved_by",
            "created_by_user",
            "authorization_reference",
            "accepted_at"
        ],
        limit_page_length=2
    )

    if len(missions) != 1:
        frappe.throw(
            "Mission sensible non autorisee.",
            frappe.PermissionError
        )

    mission = missions[0]

    if (
        not mission.authorization_reference
        or not mission.accepted_at
        or not mission.approved_by
        or mission.approved_by in (
            user,
            ticket.raised_by,
            mission.created_by_user
        )
    ):
        frappe.throw(
            "Double approbation sensible requise.",
            frappe.PermissionError
        )


def require_ticket_track(doc, user):
    config = settings()

    if config.get("multi_track_enabled") is not True:
        return

    from softsystem97.technician_os.rules import TRACKS

    technician(user)

    track = doc.get("ss97_required_track")

    if track not in TRACKS:
        frappe.throw(
            "Ticket non classe.",
            frappe.PermissionError
        )

    if TRACKS[track]["role"] not in frappe.get_roles(user):
        frappe.throw(
            "Specialite incompatible.",
            frappe.PermissionError
        )

