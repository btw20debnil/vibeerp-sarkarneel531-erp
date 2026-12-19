"""Billed as is grey (read only) on every document line, like Amount: Tab goes from the item straight to the quantity.
The name is still filled by itself (the alias that was typed, else the item's own name). Safe to run again."""
import frappe

LINES = ["Quotation Item", "Sales Order Item", "Delivery Note Item", "Sales Invoice Item", "POS Invoice Item",
         "Purchase Order Item", "Purchase Receipt Item", "Purchase Invoice Item"]


def apply():
    from frappe.custom.doctype.property_setter.property_setter import make_property_setter

    for dt in LINES:
        if frappe.get_meta(dt).has_field("custom_billed_as"):
            make_property_setter(dt, "custom_billed_as", "read_only", "1", "Check")
