# -*- coding: utf-8 -*-
"""SoftSystem97 — app Frappe (Stripe webhook, portail, notifications)."""
from __future__ import annotations

app_name = "softsystem97"
app_title = "SoftSystem97"
app_publisher = "SoftSystem97"
app_description = "Portail client commercial, Stripe webhook, notifications, finance"
app_email = "contact@softsystem97.com"
app_license = "MIT"
app_version = "1.0.0"

required_apps = ["erpnext"]
after_install = "softsystem97.patches.v1_0.stripe_accounting.execute"

# Keep password fields readable throughout the SS97 public/technician portals
# and ERPNext Desk, regardless of the surrounding light or dark theme.
# The visibility control is web-only: Desk already has native password widgets.
web_include_css = [
    "/assets/softsystem97/css/ss97_human_experience.css?v=20261119-2",
    "/assets/softsystem97/css/ss97_client_journey.css?v=20261120-1",
    "/assets/softsystem97/css/password-contrast.css?v=20261211-1",
    "/assets/softsystem97/css/portal-contrast.css?v=20261229-4",
    "/assets/softsystem97/css/technician_scroll.css?v=20261119-tech-scroll-1",
]
web_include_js = [
    "/assets/softsystem97/js/ss97_readability.js?v=20261229-4",
    "/assets/softsystem97/js/ss97_commercial_eur.js?v=20261229-2",
    "/assets/softsystem97/js/ss97_human_experience.js?v=20261119-3",
    "/assets/softsystem97/js/ss97_client_journey.js?v=20261229-5",
    "/assets/softsystem97/js/password-visibility.js?v=20261211-1",
    "/assets/softsystem97/js/ss97_recruitment_form.js?v=20261214-1",
    "/assets/softsystem97/js/ss97_candidate_documents.js?v=20261213-1",
    # Explicit session check for the technician website, including Website Users.
    # Version the URL so the browser/CDN cannot reuse the old in-flight legacy
    # auth bridge after Frappe Cloud deploys a corrected app build.
    "/assets/softsystem97/js/technician_session_auth.js?v=20261215-tech-pages-6",
    # Shared FR/EN/ES/HT technician navigation, including the missing HT choice.
    "/assets/softsystem97/js/technician_language.js?v=20261119-tech-languages-1",
    # The legacy agenda Web Page had a permanent "Chargement…" placeholder,
    # but no working script to retrieve appointments or handle errors.
    "/assets/softsystem97/js/technician_agenda.js?v=20261119-agenda-1",
    "/assets/softsystem97/js/technician_portal_ui.js?v=20261119-portal-ui-3",
    # Session-bound legacy exam link and Frappe v16 training role compatibility.
    "/assets/softsystem97/js/technician_exam_entry.js?v=20261120-exam-1",
]
app_include_css = ["/assets/softsystem97/css/password-contrast.css"]

permission_query_conditions = {
	"SS97 Client Notification": "softsystem97.portal.notifications.get_permission_query_conditions",
	"Issue": "softsystem97.portal.issue_permissions.get_permission_query_conditions",
}
has_permission = {
	"SS97 Client Notification": "softsystem97.portal.notifications.has_permission",
	"Issue": "softsystem97.portal.issue_permissions.has_permission",
}

# --- API publique (whitelist) ---
# Stripe webhook (POST, guest) :
#   /api/method/softsystem97.integrations.stripe.webhook.stripe_webhook
#   /api/method/softsystem97.integrations.stripe.webhook.webhook
#
# Portail notifications :
#   softsystem97.portal.notifications.get_my_notifications
#   softsystem97.portal.notifications.mark_read
#   softsystem97.portal.notifications.mark_all_read
#   softsystem97.portal.notifications.delete_notification
#
# Portail finance :
#   softsystem97.portal.finance.get_my_finance_kpis
#   softsystem97.portal.finance.get_my_invoices
#   softsystem97.portal.finance.get_my_contracts
#   softsystem97.portal.finance.get_my_quotations
#
# Portail contrats :
#   softsystem97.portal.contracts.list_my_contracts
#   softsystem97.portal.contracts.get_contract
#   softsystem97.portal.contracts.sign_contract
#   softsystem97.portal.contracts.refuse_contract
#   softsystem97.portal.contracts.request_modification

fixtures = [
	{
		"dt": "Role",
		"filters": [["name", "in", ["Customer", "Accounts Manager"]]],
	},
]

# Permissions portail : les APIs whitelist filtrent strictement par frappe.session.user.

extend_doctype_class = {
    "File": ["softsystem97.recruitment.private_file.PrivateApplicantFile"],
}

# Only revokes existing bridge approvals; never creates an assignment/grant.
doc_events = {
    "Job Applicant": {
        "validate": "softsystem97.recruitment.validation.validate_technician_application",
    },
    "Issue": {
        "validate": [
            "softsystem97.portal.issue_permissions.validate_ticket_classification",
            "softsystem97.integrations.ticket_bridge.payment_gate.validate_paid_issue",
            "softsystem97.integrations.ticket_bridge.cockpit_completion.validate_pilot_issue",
        ],
        "on_update": "softsystem97.remote.lifecycle.revoke_on_issue_close",
    },
    "ToDo": {
        "on_update": [
            "softsystem97.integrations.ticket_bridge.policy.revoke_changed_assignment",
            "softsystem97.remote.lifecycle.revoke_on_todo_change",
        ],
        "on_trash": [
            "softsystem97.integrations.ticket_bridge.policy.revoke_changed_assignment",
            "softsystem97.remote.lifecycle.revoke_on_todo_change",
        ],
    },
}

# Pending-only cleanup. No remote engine is controlled by this V1 scheduler.
scheduler_events = {
    "cron": {
        "*/5 * * * *": [
            "softsystem97.integrations.ticket_bridge.dispatch_scheduler.run_pending",
        ],
    },
    "all": ["softsystem97.remote.api.expire_pending_sessions"],
}


# SS97 N2 commercial route adapters.
# Backend authorization remains mandatory.
website_route_rules = [
    {
        "from_route": "/espace-technicien/cockpit-n2",
        "to_route": "ss97-n2-cockpit-pilot",
    },
    {
        "from_route": "/administration-n2/interventions",
        "to_route": "ss97-n2-admin-pilot",
    },
]


doctype_js = {
    "Issue": "public/js/ss97_mesh_ticket.js",
    "SS97 Technician Application": "public/js/ss97_director.js",
}

