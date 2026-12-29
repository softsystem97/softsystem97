"""One-time, tenant-scoped migration of SS97 commercial data."""
import frappe
from frappe.utils import today

LIST = "SS97 EUR HT"
SLUGS = """diagnostic-informatique reparation-ordinateur nettoyage-virus-malware
installation-logiciel configuration-imprimante configuration-e-mail
installation-microsoft-365 assistance-a-distance intervention-sur-site
sauvegarde-de-donnees recuperation-de-donnees configuration-reseau
depannage-internet maintenance-preventive formation-utilisateur audit-securite
installation-antivirus optimisation-pc reinstallation-windows intervention-urgente""".split()
RATES = [25,59,49,25,29,25,49,25,59,49,99,79,39,49,45,149,29,39,79,89]
PRICES = {f"ss97-prestation-{slug}-{i}": value
          for i, (slug, value) in enumerate(zip(SLUGS, RATES, strict=True), 102)}
SCRIPTS = {"SS97 Commercial Catalog API": "ss97_commercial_catalog",
           "SS97 Commercial Private API": "ss97_commercial_api"}


def rewrite(script):
    old = '"price_list": "Standard Selling", "selling": 1'
    new = '"price_list": "SS97 EUR HT", "selling": 1, "currency": "EUR"'
    if old not in script and new in script:
        return script
    if script.count(old) != 1 or '"Item Price"' not in script:
        raise ValueError("Unexpected commercial script version")
    result = script.replace(old, new)
    compile(result, "<commercial>", "exec")
    return result


def migrate_prices():
    updates = {}
    for name, method in SCRIPTS.items():
        doc = frappe.get_doc("Server Script", name, for_update=True)
        if doc.api_method != method or doc.disabled or doc.script_type != "API":
            raise ValueError("Check SS97 commercial API configuration")
        updates[name] = rewrite(doc.script)
    if not frappe.db.exists("Price List", LIST):
        frappe.get_doc(dict(doctype="Price List", price_list_name=LIST,
                             enabled=1, buying=0, selling=1, currency="EUR")).insert()
    pl = frappe.get_doc("Price List", LIST, for_update=True)
    if not pl.enabled or not pl.selling or pl.buying or pl.currency != "EUR":
        raise ValueError("Conflicting SS97 price list")
    for code, rate in PRICES.items():
        item = frappe.get_doc("Item", code)
        if item.disabled or not item.is_sales_item:
            raise ValueError("Inactive item " + code)
        key = dict(price_list=LIST, item_code=code)
        rows = frappe.get_all("Item Price", filters=key,
            fields=["price_list_rate","currency","uom","customer","valid_upto","valid_from"])
        if not rows:
            frappe.get_doc(dict(doctype="Item Price", **key, uom=item.stock_uom,
                valid_from=today(), price_list_rate=rate, currency="EUR", selling=1)).insert()
        elif (len(rows)!=1 or rows[0].price_list_rate!=rate or rows[0].currency!="EUR"
              or rows[0].customer or rows[0].valid_upto or rows[0].uom!=item.stock_uom
              or str(rows[0].valid_from or "")>today()):
            raise ValueError("Existing tariff requires review " + code)
    for name, script in updates.items():
        frappe.db.set_value("Server Script", name, "script", script)
        frappe.clear_document_cache("Server Script", name)


def migrate_pages():
    for route in ("abonnements", "comparateur", "ss97-abo-checkout", "forfaits",
                  "espace-client/abonnements-contenu", "espace-client/abonnements"):
        name = frappe.db.get_value("Web Page", {"route": route}, "name")
        if not name:
            continue
        page = frappe.get_doc("Web Page", name, for_update=True)
        js = page.javascript or ""
        content = page.main_section or ""
        changes = {}
        if "ss97_client_subscription" in content and "localStorage" in content:
            changes.update(main_section='<section id="ss97-account"><h1>Mon abonnement</h1><p>Vérification en cours…</p></section>',
                           javascript="", no_cache=1)
        elif "ss97_commercial_catalog" in js and "create_subscription_checkout" in js:
            # Keep unrelated navigation helpers. Only retire the legacy chooser.
            start = js.rfind("(function(){", 0, js.find("function benefits(p)"))
            end = js.find("})();", js.find("Catalogue indisponible.</p>"))
            if start >= 0 and end > start and "function choose(code,button)" in js[start:end]:
                changes["javascript"] = js[:start] + js[end+5:]
        if changes:
            import json
            from pathlib import Path
            backup = Path(frappe.get_site_path("private", "backups", "ss97_catalog_20261228"))
            backup.mkdir(parents=True, mode=0o700, exist_ok=True)
            from hashlib import sha256
            path = backup / (sha256(name.encode()).hexdigest() + ".json")
            if not path.exists():
                path.write_text(json.dumps({"name": name, "previous": {k:page.get(k) for k in changes}}))
            frappe.db.set_value("Web Page", name, changes)
            frappe.clear_document_cache("Web Page", name)


def execute():
    if frappe.local.site not in ("erpnext-xyq-hym.v.frappe.cloud","app.softsystem97.com"):
        return
    for operation in (migrate_prices, migrate_pages):
        frappe.db.savepoint(operation.__name__)
        try:
            operation()
        except Exception:
            frappe.db.rollback(save_point=operation.__name__)
            frappe.log_error(title="SS97 catalogue " + operation.__name__, message=frappe.get_traceback())
