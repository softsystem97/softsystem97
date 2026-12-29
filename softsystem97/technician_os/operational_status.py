"""Read-only site checks. Never return credentials, configuration objects or user IDs."""
import frappe
from . import api
from .rules import TRACKS


@frappe.whitelist(methods=["GET"])
def status():
    api._manager()
    from softsystem97.integrations.ticket_bridge import policy
    from softsystem97.integrations.stripe.payment_sync import stripe_mode, payments_live_enabled, resolve_webhook_secret
    from softsystem97.integrations.stripe.settings import config_value, stripe_client
    from frappe.utils import cint
    from softsystem97.remote import api as remote
    def check(fn):
        try:
            fn()
            return True
        except Exception:
            return False
    def cfg(key):
        value = frappe.conf.get(key)
        return value if isinstance(value,dict) else {}
    bridge = cfg("ss97_ticket_bridge")
    mesh = cfg("ss97_mesh_presence")
    mode = stripe_mode() if check(stripe_mode) else "unknown"
    from softsystem97.integrations.ticket_bridge import issue_script_review
    try:
        scripts=issue_script_review.inventory(frappe)
        reviewed=issue_script_review.approval_state(scripts,bridge.get("approved_issue_scripts"),
            bridge.get("issue_scripts_reviewed"),bridge.get("issue_scripts_review_reference"))["approved"]
    except Exception:
        reviewed=False
    def webhook():
        if not resolve_webhook_secret(True):
            raise ValueError()
    return {
        "scripts_reviewed":bool(reviewed),
        "stripe_webhook_set":check(webhook),
        "bridge_enabled":bridge.get("enabled") is True,
        "bridge_valid":check(policy.settings),
        "multi_track":bridge.get("multi_track_enabled") is True,
        "assistance_valid":check(remote._settings),
        "mesh_configured":mesh.get("enabled") is True and mesh.get("console_enabled") is True
            and all(isinstance(mesh.get(k),str) and mesh[k].strip()
                    for k in ("reporter","session_id","ticket","customer","binding")),
        "levels":{item["role"]:frappe.db.count(api.PROFILE,{"track":key,"state":"ACTIVE"})
                  for key,item in TRACKS.items()},
        "stripe_mode":mode,
        "stripe_live_flag":bool(payments_live_enabled()),
        "stripe_test_box":bool(cint(config_value("test_mode",1))),
        "stripe_client_configured":mode=="live" and check(stripe_client)
    }
