"""Scoped service capabilities over native Issue/ToDo, disabled by default.

No Issue DocPerm is granted. Each privileged write below follows identity, scope,
allowlist and transaction checks; native validation/workflow hooks still run.
"""
import hashlib
from functools import wraps
import json
from html import escape

import frappe
from frappe.utils import strip_html

from . import historical, policy, payment_gate

EVENT = 'SS97 Ticket Bridge Event'
FIELDS = ['name', 'subject', 'status', 'modified', 'priority']


class BridgeConflict(frappe.ValidationError):
    http_status_code = 409


def transaction_conflict(method):
    @wraps(method)
    def wrapped(*args, **kwargs):
        try:
            return method(*args, **kwargs)
        except (frappe.QueryDeadlockError, frappe.QueryTimeoutError, frappe.TimestampMismatchError):
            # Let the HTTP request boundary roll back; never commit or roll back
            # somebody else's transaction inside a service capability.
            raise BridgeConflict('Conflit temporaire. Réessayez avec la même clé de requête.') from None
    return wrapped


def _text(value, label, maximum):
    if not isinstance(value, str) or not value.strip() or len(value) > maximum:
        frappe.throw(f'{label} invalide.')
    return value.strip()


def _issue(name, lock=False):
    name = _text(name, 'Ticket', 140)
    exists = frappe.db.get_value('Issue', name, 'name', for_update=True) if lock else frappe.db.exists('Issue', name)
    if not exists:
        frappe.throw('Ticket inaccessible.', frappe.PermissionError)
    return frappe.get_doc('Issue', name, for_update=lock)


def _begin(action, request_id, data):
    """Serialize per actor in the request transaction, then use a unique receipt.

    Locking reads avoid stale repeatable-read snapshots on concurrent retries.
    No commit: receipt, Issue, history and mail succeed or roll back together.
    """
    user = policy.active_user()
    request_id = _text(request_id, 'Identifiant de requête', 100)
    name = hashlib.sha256(f'{user}\0{request_id}'.encode()).hexdigest()
    digest = hashlib.sha256(json.dumps([action, data], sort_keys=True).encode()).hexdigest()
    frappe.db.get_value('User', user, 'name', for_update=True)
    if frappe.db.get_value(EVENT, name, 'name', for_update=True):
        event = frappe.get_doc(EVENT, name, for_update=True)
        if event.actor != user or event.action != action or event.request_hash != digest:
            frappe.throw('Identifiant de requête déjà utilisé avec un autre contenu.')
        if not event.response_json:
            frappe.throw('Requête incomplète, réessayer plus tard.')
        return event, json.loads(event.response_json)
    event = frappe.get_doc(dict(doctype=EVENT, name=name, actor=user, action=action,
                                request_hash=digest))
    event.insert(ignore_permissions=True)
    return event, None


def _finish(event, doc, detail, response):
    event.issue = doc.name
    event.detail = detail
    event.response_json = json.dumps(response, default=str)
    event.save(ignore_permissions=True)
    return response



def _notification_technician(user):
    config = policy.settings()
    if config.get("multi_track_enabled") is True:
        try:
            return policy.technician(user) == user
        except frappe.PermissionError:
            return False
    return config["technician_role"] in frappe.get_roles(user)


def _notify(doc, users, title):
    config = policy.settings()
    for user in sorted({user for user in users if user}):
        if not user or not frappe.db.get_value('User', user, 'enabled'):
            continue
        # Narrow producer: recipients are calculated on the server, never HTTP input.
        frappe.get_doc(dict(doctype='SS97 Client Notification', for_user=user,
            title=title, message=f'{doc.name} — {doc.status}', customer=doc.customer,
            reference_doctype='Issue', reference_name=doc.name)).insert(ignore_permissions=True)
        if config.get('email_enabled') is True:
            account_name = _text(config.get('email_account'), 'Compte sortant', 140)
            account = frappe.db.get_value('Email Account', account_name,
                                         ['email_id', 'enable_outgoing'], as_dict=True)
            if not account or not account.enable_outgoing:
                frappe.throw('Compte sortant validé requis ; opération annulée.')
            # Queue only new events. No flush, resend, historical sweep or early commit.
            frappe.sendmail(recipients=[user], sender=account.email_id, subject=title,
                            message=escape(f'{doc.name} — {doc.status}'), delayed=True,
                            reference_doctype='Issue', reference_name=doc.name)


def _client_recipient(doc):
    # Notification delivery must not outlive the actual client's authorization.
    user = doc.raised_by
    customer = policy.client_customer_for_user(user)
    return user if customer and customer == doc.customer else None


def _result(doc, audience):
    return {field: str(doc.get(field) or '') for field in FIELDS} | {
        'description': strip_html(doc.description or ''),
        'allowed_statuses': policy.TRANSITIONS.get(doc.status, []) if audience == 'technician' else [],
    }


@frappe.whitelist(methods=['GET'])
def session_info(audience='technician', commercial=False):
    policy.settings()
    if commercial in (True, 1, '1', 'true') and not historical.enabled():
        frappe.throw('Fournisseur métier historique requis pour le portail commercial.', frappe.PermissionError)
    user = policy.actor(audience)
    return {'user': user, 'audience': audience}


@frappe.whitelist(methods=['GET'])
def list_tickets(audience='technician', offset=0):
    policy.settings()
    offset = max(0, min(int(offset), 100000))
    if audience == 'technician':
        user = policy.technician()
        # Assignment bounds the service query; no global Issue read grant.
        rows = frappe.db.sql("""SELECT i.name, i.subject, i.status, i.modified, i.priority
            FROM `tabIssue` i WHERE EXISTS (SELECT 1 """ + policy.approved_assignment_query() + """
              AND t.reference_name=i.name AND t.allocated_to=%s)
            ORDER BY i.modified DESC, i.name DESC LIMIT 50 OFFSET %s""", (user, offset), as_dict=True)
    elif audience == 'client':
        user, client = policy.customer()
        rows = frappe.get_all('Issue', filters={'customer': client, 'raised_by': user},
            fields=FIELDS, order_by='modified desc, name desc', start=offset, page_length=50)
    else:
        frappe.throw('Espace invalide.', frappe.PermissionError)
    return {'tickets': rows, 'offset': offset, 'page_size': 50}


@frappe.whitelist(methods=['GET'])
def get_ticket(name, audience='technician', commercial=False):
    policy.actor(audience)
    if commercial in (True, 1, '1', 'true') and not historical.enabled():
        frappe.throw('Fournisseur métier historique requis pour le portail commercial.', frappe.PermissionError)
    doc = _issue(name)
    policy.authorize(doc, audience)
    history = frappe.get_all(EVENT, filters={'issue': doc.name},
        fields=['creation', 'action', 'detail'], order_by='creation desc, name desc', page_length=200)
    history.reverse()
    ticket = _result(doc, audience)
    if commercial in (True, 1, '1', 'true'):
        if audience != 'technician':
            frappe.throw('Espace technicien requis.', frappe.PermissionError)
        def permitted(operation, target=''):
            # Query the exact existing server authorization contract, never the catalogue.
            messages = list(getattr(frappe.local, 'message_log', None) or [])
            try:
                historical.require_authorization(operation, doc,
                    technician=frappe.session.user, target_status=target)
                return True
            except frappe.PermissionError:
                return False
            finally:
                frappe.local.message_log = messages
        ticket['allowed_statuses'] = [target for target in ticket['allowed_statuses']
            if permitted('status', target)]
        ticket['can_add_intervention'] = doc.status != 'Closed' and permitted('intervention')
    return {'ticket': ticket, 'history': history}


@frappe.whitelist(methods=['POST'])
@transaction_conflict
def create_ticket(subject, description, request_id):
    user, client = policy.customer()
    subject = _text(subject, 'Sujet', 140)
    description = _text(description, 'Description', 10000)
    event, previous = _begin('create', request_id, [subject, description])
    if previous is not None:
        policy.authorize(_issue(previous['name'], lock=True), 'client')
        return previous
    business = historical.require_authorization('create', customer=client, target_status='Open')
    doc = frappe.get_doc(dict(doctype='Issue', subject=subject, description=escape(description),
                             customer=client, raised_by=user, status='Open'))
    # Client/customer are session-derived. No user-supplied fields, assignment or identity.
    from . import identity_guard
    with policy.native_issue_writer():
        with identity_guard.creation(doc, user, client):
            doc.insert()
    if (
        frappe.db.get_value("Issue", doc.name, "customer") != client
        or frappe.db.get_value("Issue", doc.name, "raised_by") != user
    ):
        frappe.throw(
            "Rattachement client non confirme.",
            frappe.PermissionError
        )
    _notify(doc, [user], 'Confirmation d’ouverture du ticket')
    return _finish(event, doc, 'Ticket ouvert' + business, _result(doc, 'client'))


@frappe.whitelist(methods=['POST'])
@transaction_conflict
def assign_ticket(name, technician, request_id):
    policy.dispatcher()
    policy.technician(technician)
    doc = _issue(name, lock=True)
    doc.check_permission('write')
    policy.require_ticket_track(doc, technician)
    event, previous = _begin('assign', request_id, [name, technician])
    if previous is not None:
        return previous  # Acknowledgment only; never creates/restores an approval.
    if doc.status == 'Closed':
        frappe.throw('Un ticket clôturé ne peut pas être attribué.')

    if policy.settings().get("multi_track_enabled") is True:

        current = frappe.db.sql(
            """SELECT allocated_to FROM `tabToDo`
               WHERE reference_type='Issue'
                 AND reference_name=%s
                 AND status='Open'
               FOR UPDATE""",
            (name,)
        )

        approvals = frappe.db.sql(
            """SELECT technician
               FROM `tabSS97 Ticket Bridge Event`
               WHERE issue=%s AND action='assign'
                 AND revoked=0
               FOR UPDATE""",
            (name,)
        )

        if any(
            row[0] != technician
            for row in current + approvals
        ):
            frappe.throw(
                "Une autre affectation existe.",
                frappe.PermissionError
            )

    previously_approved = policy.assigned(name, technician)
    payment_gate.require_paid_intervention(doc.name, 'assign')
    business = historical.require_authorization('assign', doc, technician=technician)
    if historical.enabled() and doc.ss97_technician != technician:
        # A single historical assignee replaces prior approvals permanently.
        # Merely restoring the legacy field must not resurrect an old capability.
        # The current receipt has no Issue yet and is sealed below only on success.
        frappe.db.set_value(EVENT, {'issue': name, 'action': 'assign', 'revoked': 0},
            'revoked', 1, update_modified=False)
        doc.ss97_technician = technician
        doc.save(ignore_permissions=True)  # Existing admin Issue/write already checked.
    filters = {'reference_type': 'Issue', 'reference_name': name,
               'allocated_to': technician, 'status': 'Open'}
    existing = frappe.db.exists('ToDo', filters)
    if not existing:
        # Native lifecycle keeps _assign/timeline; ToDo does not grant bridge access by itself.
        todo = frappe.get_doc(dict(doctype='ToDo', **filters, assigned_by=frappe.session.user,
                                  description='Intervention Soft System 97')).insert()
        existing_name = todo.name
    else:
        existing_name = existing
    event.assignment = existing_name
    event.technician = technician
    response = _finish(event, doc, 'Intervention attribuée' + business,
                       {'name': name, 'already_assigned': bool(existing)})
    if not previously_approved:
        _notify(doc, [technician], 'Nouvelle intervention attribuée')
    return response


@frappe.whitelist(methods=['POST'])
@transaction_conflict
def update_status(name, status, expected_modified, request_id):
    policy.technician()
    doc = _issue(name, lock=True)
    policy.authorize(doc, 'technician')
    policy.require_sensitive_work(doc, "status")
    status = _text(status, 'Statut', 30)
    event, previous = _begin('status', request_id, [name, status, expected_modified])
    if previous is not None:
        return previous
    if str(doc.modified) != expected_modified:
        frappe.throw('Ticket modifié entre-temps. Rechargez avant de réessayer.', frappe.TimestampMismatchError)
    if status not in policy.TRANSITIONS.get(doc.status, []):
        frappe.throw('Transition de statut interdite.')
    payment_gate.require_paid_intervention(doc.name, 'status')
    business = historical.require_authorization('status', doc,
        technician=frappe.session.user, target_status=status)
    doc.status = status  # The only writable Issue field exposed by this capability.
    with policy.native_issue_writer():
        doc.save()
    doc.add_comment('Comment', escape(f'Statut : {status}'))
    users = [r.allocated_to for r in frappe.get_all('ToDo', filters={
        'reference_type': 'Issue', 'reference_name': name, 'status': 'Open'}, fields=['allocated_to'])
        if (frappe.db.get_value('User', r.allocated_to, 'enabled') and
            _notification_technician(r.allocated_to) and
            policy.assigned(name, r.allocated_to))]
    _notify(doc, users + [_client_recipient(doc)],
            'Ticket clôturé' if status == 'Closed' else 'Avancement du ticket')
    return _finish(event, doc, status + business, _result(doc, 'technician'))


@frappe.whitelist(methods=['POST'])
@transaction_conflict
def add_intervention(name, content, request_id, audience='technician'):
    policy.actor(audience)
    doc = _issue(name, lock=True)
    policy.authorize(doc, audience)
    if audience == "technician":
        policy.require_sensitive_work(doc, "comment")
    content = _text(strip_html(_text(content, 'Commentaire', 5000)), 'Commentaire', 5000)
    event, previous = _begin('comment', request_id, [name, content, audience])
    if previous is not None:
        return previous  # Current authorization was rechecked before reading the receipt.
    if doc.status == 'Closed':
        frappe.throw('Ticket clôturé : commentaire refusé.')
    if audience == 'technician':
        payment_gate.require_paid_intervention(doc.name, 'intervention')
    business = historical.require_authorization('intervention', doc,
        technician=frappe.session.user) if audience == 'technician' else ''
    comment = doc.add_comment('Comment', escape(content))
    return _finish(event, doc, content + business, {'name': name, 'comment': comment.name})


@frappe.whitelist(methods=['GET'])
def get_notifications(audience='technician', offset=0):
    policy.settings()
    user = policy.actor(audience)
    rows = frappe.get_all('SS97 Client Notification', filters={
        'for_user': user, 'reference_doctype': 'Issue'},
        fields=['name', 'title', 'message', 'is_read', 'reference_name', 'creation'],
        order_by='creation desc', start=max(0, min(int(offset), 100000)), page_length=50)
    allowed = []
    for row in rows:
        try:
            policy.authorize(_issue(row.reference_name), audience)
        except frappe.PermissionError:
            continue
        allowed.append(row)
    return {'notifications': allowed}


@frappe.whitelist(methods=["POST"])
def classify_ticket(name, track):
    from softsystem97.technician_os.rules import TRACKS

    policy.dispatcher()

    if policy.settings().get("multi_track_enabled") is not True:
        frappe.throw("Classification non activee.",
                     frappe.PermissionError)

    if not isinstance(track, str) or track not in TRACKS:
        frappe.throw("Specialite invalide.",
                     frappe.PermissionError)

    doc = _issue(name, lock=True)
    doc.check_permission("write")

    if doc.status == "Closed":
        frappe.throw("Ticket ferme.",
                     frappe.PermissionError)

    if doc.get("ss97_required_track") == track:
        return {"name": name, "track": track}

    if frappe.db.exists(EVENT, {
        "issue": name,
        "action": "assign"
    }):
        frappe.throw(
            "Reclassification apres attribution interdite.",
            frappe.PermissionError
        )

    frappe.db.set_value(
        "Issue", name,
        "ss97_required_track", track
    )

    doc.add_comment(
        "Comment",
        "Classification administrative SS97 : " + track
    )

    return {"name": name, "track": track}
