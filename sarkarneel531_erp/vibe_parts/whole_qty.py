"""Quantities are whole numbers in this shop (pieces): 1, not 1.000. Every quantity box on the bills, stock entries,
orders and stock records is shown with no decimals, and every unit used on an item only takes whole numbers, so 1.5
is refused. Rates and amounts are not touched. Safe to run again."""
import frappe

DOCTYPES = [
    "Quotation", "Quotation Item", "Sales Order", "Sales Order Item", "Delivery Note", "Delivery Note Item",
    "Sales Invoice", "Sales Invoice Item", "POS Invoice", "POS Invoice Item",
    "Purchase Order", "Purchase Order Item", "Purchase Receipt", "Purchase Receipt Item",
    "Purchase Invoice", "Purchase Invoice Item", "Material Request", "Material Request Item",
    "Stock Entry", "Stock Entry Detail", "Stock Reconciliation Item", "Packed Item", "Pick List Item",
    "Bin", "Stock Ledger Entry", "POS Closing Entry", "POS Invoice Reference",
]


def _qty_fields(dt):
    meta = frappe.get_meta(dt)
    return [df.fieldname for df in meta.fields if df.fieldtype == "Float" and "qty" in df.fieldname]


def setup():
    from sarkarneel531_erp.vibe_parts.setters import make_property_setter

    for dt in DOCTYPES:
        if not frappe.db.exists("DocType", dt):
            continue
        for fn in _qty_fields(dt):
            make_property_setter(dt, fn, "precision", "0", "Select")

    used = set(frappe.get_all("Item", pluck="stock_uom")) | set(frappe.get_all("UOM Conversion Detail", pluck="uom"))
    used |= {"Nos", "Pcs", "Unit"}
    for uom in used:
        if uom and frappe.db.exists("UOM", uom) and not frappe.db.get_value("UOM", uom, "must_be_whole_number"):
            frappe.db.set_value("UOM", uom, "must_be_whole_number", 1)
