"""The barcode scan box is not used on invoices or orders (Sales Invoice, Purchase Invoice, Purchase Order, Sales Order):
hidden. Runs after the main setup on every migrate, so nothing switches it back on."""
import frappe
from frappe.custom.doctype.property_setter.property_setter import make_property_setter

INVOICES = ["Sales Invoice", "Purchase Invoice", "Purchase Order", "Sales Order"]


def apply():
    for doctype in INVOICES:
        if frappe.get_meta(doctype).has_field("scan_barcode"):
            make_property_setter(doctype, "scan_barcode", "hidden", "1", "Check", validate_fields_for_doctype=False)
    frappe.db.commit()
