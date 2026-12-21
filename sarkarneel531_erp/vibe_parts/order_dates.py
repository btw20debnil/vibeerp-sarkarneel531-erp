"""Dates nobody fills in here, hidden and filled in by themselves:
- Sales Order Delivery Date and Purchase Order Required By (an order here is not for a day): the order date.
- Payment Due Date on Sales, Purchase and POS Invoices: the invoice date (on a purchase, the supplier's bill date if given).
  ERPNext refuses a due date before the invoice date, so a hidden one always follows the invoice date. A payment terms
  template, if one is ever used, still sets its own dates."""
import frappe


def hide_delivery_date():
    """Hide Delivery Date (Sales Order) and Required By (Purchase Order), on the order and its lines. The date is still
    filled (the order date) so ERPNext's own check passes."""
    from sarkarneel531_erp.vibe_parts.setters import make_property_setter

    for doctype, field in (("Sales Order", "delivery_date"), ("Sales Order Item", "delivery_date"),
                           ("Purchase Order", "schedule_date"), ("Purchase Order Item", "schedule_date"),
                           ("Purchase Order Item", "expected_delivery_date"),
                           ("Sales Invoice", "due_date"), ("Purchase Invoice", "due_date"), ("POS Invoice", "due_date")):
        # not mandatory first: ERPNext refuses to hide a box that is still mandatory
        make_property_setter(doctype, field, "reqd", "0", "Check")
        make_property_setter(doctype, field, "hidden", "1", "Check")
        # and not as a column, a filter or a line on the print either
        make_property_setter(doctype, field, "in_list_view", "0", "Check")
        make_property_setter(doctype, field, "in_standard_filter", "0", "Check")
        make_property_setter(doctype, field, "print_hide", "1", "Check")


def fill_delivery_date(doc, method=None):
    """A hidden Delivery Date / Required By still needs a value: the order date."""
    field = "delivery_date" if doc.doctype == "Sales Order" else "schedule_date"
    date = doc.get("transaction_date") or frappe.utils.today()
    if not doc.get(field):
        doc.set(field, date)
    for row in doc.get("items") or []:
        if not row.get(field):
            row.set(field, doc.get(field))


def fill_due_date(doc, method=None):
    """Sales / Purchase / POS Invoice before_validate: the hidden Payment Due Date is the invoice date (or a purchase's
    bill date), never earlier. With a payment terms template ERPNext works the dates out itself."""
    if doc.get("payment_terms_template") or doc.docstatus != 0:
        return
    day = doc.get("bill_date") if doc.doctype == "Purchase Invoice" and doc.get("bill_date") else doc.get("posting_date")
    day = frappe.utils.getdate(day or frappe.utils.today())
    if not doc.get("due_date") or frappe.utils.getdate(doc.due_date) < day:
        doc.due_date = day
    for row in doc.get("payment_schedule") or []:
        if not row.get("due_date") or frappe.utils.getdate(row.due_date) < day:
            row.due_date = day
