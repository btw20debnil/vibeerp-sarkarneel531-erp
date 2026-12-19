"""Sales Order / Purchase Order: the Delivery Date / Required By boxes are hidden (an order here is not scheduled for a day)
and filled with the order date."""
import frappe


def hide_delivery_date():
    """Hide Delivery Date (Sales Order) and Required By (Purchase Order), on the order and its lines. The date is still
    filled (the order date) so ERPNext's own check passes."""
    from frappe.custom.doctype.property_setter.property_setter import make_property_setter

    for doctype, field in (("Sales Order", "delivery_date"), ("Sales Order Item", "delivery_date"),
                           ("Purchase Order", "schedule_date"), ("Purchase Order Item", "schedule_date")):
        make_property_setter(doctype, field, "hidden", "1", "Check")
        make_property_setter(doctype, field, "reqd", "0", "Check")


def fill_delivery_date(doc, method=None):
    """A hidden Delivery Date / Required By still needs a value: the order date."""
    field = "delivery_date" if doc.doctype == "Sales Order" else "schedule_date"
    date = doc.get("transaction_date") or frappe.utils.today()
    if not doc.get(field):
        doc.set(field, date)
    for row in doc.get("items") or []:
        if not row.get(field):
            row.set(field, doc.get(field))
