"""Ready-made part: a walk-in customer at every counter (Viberp), so a cash sale never stops to ask for one. A customer
chosen on the counter or on the bill is never replaced. Safe to run again."""
import frappe

NAME = "Walk-in Customer"


def walk_in():
    """The walk-in customer's record name ("" before the company's customer groups exist)."""
    have = frappe.db.get_value("Customer", {"customer_name": NAME}, "name")
    if have:
        return have
    group = frappe.db.get_value("Customer Group", {"is_group": 0, "name": ["in", ["Individual", "Retail"]]}, "name") or frappe.db.get_value("Customer Group", {"is_group": 0}, "name")
    area = frappe.db.get_value("Territory", {"is_group": 0}, "name")
    if not group or not area:
        return ""
    doc = frappe.get_doc({"doctype": "Customer", "customer_name": NAME, "customer_type": "Individual", "customer_group": group, "territory": area})
    doc.insert(ignore_permissions=True)
    return doc.name


def on_profile(doc, method=None):
    if not doc.get("customer"):
        doc.customer = walk_in() or None


def on_invoice(doc, method=None):
    if doc.get("customer") or not (doc.doctype == "POS Invoice" or doc.get("is_pos")) or not doc.get("pos_profile"):
        return
    doc.customer = frappe.db.get_value("POS Profile", doc.pos_profile, "customer") or walk_in() or None


def setup():
    profiles = frappe.get_all("POS Profile", filters={"customer": ["is", "not set"]}, pluck="name")
    name = walk_in() if profiles or frappe.db.exists("Company", {}) else ""
    for profile in profiles if name else []:
        frappe.db.set_value("POS Profile", profile, "customer", name)
    frappe.db.commit()
