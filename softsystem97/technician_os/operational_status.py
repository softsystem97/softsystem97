"""Read-only site checks. Never return credentials, configuration objects or user IDs."""
import frappe
from . import api
from .rules import TRACKS


@frappe.whitelist(methods=["GET"])
def status():
    api._manager()
    from softsystem97.integrations.ticket_bridge import policy
    from softsystem97.integrations.stripe.payment_sync import stripe_mode, payments_live_enabled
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
    return {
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
