"""The item code and item name are always the same here, so a user sees the name once. The item code box stays
(it is what picks the item and what import uses) and is labelled "Item Name"; the duplicate name text is hidden.
Nothing is renamed or removed in the database, existing records are not touched."""

import frappe
from frappe.custom.doctype.property_setter.property_setter import make_property_setter

LINE_DOCTYPES = [
    "Quotation Item", "Sales Order Item", "Delivery Note Item", "Sales Invoice Item", "POS Invoice Item",
    "Purchase Order Item", "Purchase Receipt Item", "Purchase Invoice Item", "Stock Entry Detail",
    "Material Request Item", "Purchase Receipt Item Supplied", "Packed Item", "Pick List Item",
    "Stock Reconciliation Item", "Item Price", "Bin", "Stock Ledger Entry",
]
LABEL = "Item Name"


def _set(dt, field, prop, value, typ):
    make_property_setter(dt, field, prop, value, typ, validate_fields_for_doctype=False)


def apply():
    for dt in LINE_DOCTYPES + ["Item"]:
        if not frappe.db.exists("DocType", dt):
            continue
        meta = frappe.get_meta(dt)
        if not (meta.has_field("item_code") and meta.has_field("item_name")):
            continue
        _set(dt, "item_code", "label", LABEL, "Data")
        _set(dt, "item_name", "hidden", "1", "Check")
        _set(dt, "item_name", "reqd", "0", "Check")
        _set(dt, "item_name", "in_list_view", "0", "Check")
        _set(dt, "item_name", "in_standard_filter", "0", "Check")
        _set(dt, "item_name", "print_hide", "1", "Check")
        _set(dt, "item_name", "report_hide", "1", "Check")
        if dt == "Item":
            _set(dt, "item_code", "in_list_view", "1", "Check")
            _set(dt, "item_code", "in_standard_filter", "1", "Check")
            _set(dt, "item_code", "bold", "1", "Check")
    frappe.clear_cache()


def fill_item_name(doc, method=None):
    """Item: one box is enough. The hidden name is filled from the code (the standard also does this on save)."""
    if doc.get("item_code") and not doc.get("item_name"):
        doc.item_name = doc.item_code
