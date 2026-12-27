"""Opt-in MeshCentral presence for one approved pilot session. No desktop control."""
import time

import frappe
from . import api


def _binding(session_id):
    api._settings()
    cfg = frappe.conf.get("ss97_mesh_presence")
    if not isinstance(cfg, dict) or cfg.get("enabled") is not True:
        frappe.throw("Présence MeshCentral inactive.", frappe.PermissionError)
    if not all(isinstance(cfg.get(k), str) and cfg[k].strip()
               for k in ("reporter", "session_id", "ticket", "customer", "binding")):
        frappe.throw("Configuration incomplète.", frappe.PermissionError)
    if cfg["session_id"] != session_id:
        frappe.throw("Session non liée.", frappe.PermissionError)
    return cfg


def _approved(cfg):
    session = api._session(cfg["session_id"])
    if (session.state != "CLIENT_APPROVED" or not session.consented_at
            or api._expired(session) or session.customer != cfg["customer"]
            or session.ticket_name != cfg["ticket"]):
        frappe.throw("Session indisponible.", frappe.PermissionError)
    return session


def _key(cfg):
    return "ss97:mesh:presence:" + cfg["session_id"] + ":" + cfg["binding"]


@frappe.whitelist(methods=["POST"])
def report(session_id, binding, status, observed_at):
    cfg = _binding(session_id)
    user = frappe.session.user
    if (user in ("Guest", "Administrator") or user != cfg["reporter"]
            or binding != cfg["binding"] or status not in ("online", "offline", "unknown")):
        frappe.throw("Collecteur refusé.", frappe.PermissionError)
    session = _approved(cfg)
    if user in (session.client_user, session.technician):
        frappe.throw("Collecteur distinct requis.", frappe.PermissionError)
    if not str(observed_at).isdigit() or not 0 <= time.time() - int(observed_at) < 30:
        frappe.throw("Mesure périmée.", frappe.PermissionError)
    frappe.cache.set_value(_key(cfg), (status, int(observed_at)), expires_in_sec=60)
    return {"received": True}


@frappe.whitelist(methods=["GET"])
def presence(session_id):
    cfg = _binding(session_id)
    session = _approved(cfg)
    actor = api._authorized(session, "technician")
    ticket = api._issue(session.ticket_name)
    api._revalidate_remote_technician(ticket, actor)
    api.historical.require_authorization("intervention", ticket, technician=actor)
    value = frappe.cache.get_value(_key(cfg))
    if not value or not 0 <= time.time() - value[1] < 60:
        return {"agent_status": "unknown"}
    return {"agent_status": value[0], "observed_at": value[1]}
