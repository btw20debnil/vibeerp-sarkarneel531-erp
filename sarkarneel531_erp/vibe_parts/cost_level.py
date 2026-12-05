"""Cost fields of invoice lines move to permlevel 7, which the standard role "All" does not have, and only the
cost roles get it. Cashier and the Sales and Purchase Executive also get read on Stock Settings (the counter and stock
screens read it; no cost in it)."""

import frappe
from frappe.custom.doctype.property_setter.property_setter import make_property_setter

PRIVATE_LEVEL = 7
COST_LINE_FIELDS = ["valuation_rate", "incoming_rate", "margin_type", "margin_rate_or_amount", "rate_with_margin", "base_rate_with_margin"]
# child table -> parent whose permission rows decide who reads the child's field
LINES = {"Sales Invoice Item": "Sales Invoice", "POS Invoice Item": "POS Invoice", "Delivery Note Item": "Delivery Note"}
LEVEL_ROLES = ["Business Owner", "System Manager", "Stock Manager", "Accounts Manager", "Accounts User", "Purchase Manager"]
SETTINGS_READERS = ["Cashier", "Sales and Purchase Executive"]


def apply():
    from frappe.permissions import add_permission, update_permission_property

    for child, parent in LINES.items():
        if not frappe.db.exists("DocType", child):
            continue
        meta = frappe.get_meta(child)
        for n in COST_LINE_FIELDS:
            if meta.has_field(n):
                make_property_setter(child, n, "permlevel", str(PRIVATE_LEVEL), "Int", validate_fields_for_doctype=False)
        for role in LEVEL_ROLES:
            if not frappe.db.exists("Role", role):
                continue
            if not (
                frappe.db.exists("Custom DocPerm", {"parent": parent, "role": role, "permlevel": 0})
                or frappe.db.exists("DocPerm", {"parent": parent, "role": role, "permlevel": 0})
            ):
                add_permission(parent, role, 0)
                update_permission_property(parent, role, 0, "read", 1)
            add_permission(parent, role, PRIVATE_LEVEL)
            update_permission_property(parent, role, PRIVATE_LEVEL, "read", 1)
    # these roles read Stock Settings (allow_negative_stock), never write it
    for role in SETTINGS_READERS:
        if not frappe.db.exists("Role", role):
            continue
        add_permission("Stock Settings", role, 0)
        for k, v in (("read", 1), ("write", 0), ("create", 0), ("delete", 0)):
            update_permission_property("Stock Settings", role, 0, k, v)
    frappe.clear_cache()
