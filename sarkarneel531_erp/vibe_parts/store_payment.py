"""A store's payment to RG Spare, shown to RG Spare to receive (RG Shop-1 pays RG Spare).

When RG Shop-1 (a company that is not the head) pays the supplier named like the head store ("RG Spare") with Supplier
Payment, a draft Customer Payment is made in RG Spare's company for the customer named like RG Shop-1 ("RG Shop-1") with
the same amount. In RG Spare's Sales Invoice list, Receive Payment shows these drafts with the invoices each would
clear (oldest first); RG Spare may change the amount, then submits it, which clears the sales invoices through the
ordinary Customer Payment. Nothing is made for RG Spare if it has no open invoice for that store (RG Shop-1's own
payment is never blocked). Cancelling RG Shop-1's payment removes the draft; once RG Spare has received it, RG Shop-1 must
first ask RG Spare to cancel. No store name is written here: the names come from the company's Store name. Viberp."""
import frappe
from frappe import _
from frappe.utils import flt

from sarkarneel531_erp.vibe_parts.company_stores import head_company, store_name

CP = "Customer Payment"
SP = "Supplier Payment"


def _owed(head, customer):
    return flt(sum(frappe.get_all("Sales Invoice", filters={"customer": customer, "company": head, "docstatus": 1, "is_return": 0,
                                                            "outstanding_amount": [">", 0]}, pluck="outstanding_amount")))


def make_draft(sp, company):
    """Supplier Payment on_submit (after the payment is made): the draft for RG Spare, when it applies."""
    head = head_company()
    if not head or company == head or sp.supplier != store_name(head):
        return
    customer = store_name(company)
    if not customer:
        return
    if not frappe.db.exists("Customer", customer):  # the head store's customer for this store, made the first time
        frappe.get_doc({"doctype": "Customer", "customer_name": customer, "customer_group": frappe.db.get_single_value(
            "Selling Settings", "customer_group") or frappe.db.get_value("Customer Group", {"is_group": 0}, "name"),
            "territory": frappe.db.get_single_value("Selling Settings", "territory") or "All Territories",
            "custom_customer_store": store_name(head)}).insert(ignore_permissions=True)
    # the whole amount the store sent; what the invoices do not take stays with the customer as an advance
    doc = frappe.get_doc({"doctype": CP, "customer": customer, "amount": flt(sp.amount), "payment_date": sp.payment_date,
                          "store_payment": sp.name, "transfer_status": "Pending"})
    doc.flags.from_store_payment = True
    doc.insert(ignore_permissions=True)
    frappe.db.set_value(SP, sp.name, "transfer_status", "Pending", update_modified=False)


def drop_draft(sp):
    """Supplier Payment on_cancel: remove the draft; refuse once RG Spare has received it."""
    for name in frappe.get_all(CP, filters={"store_payment": sp.name, "docstatus": ["!=", 2]}, pluck="name"):
        if frappe.db.get_value(CP, name, "docstatus") == 1:
            frappe.throw(_("RG Spare has already received this payment ({0}). Ask RG Spare to cancel it first.").format(name))
        frappe.delete_doc(CP, name, force=1, ignore_permissions=True)


def on_receive(doc, method=None):
    """Customer Payment on_submit / on_cancel: mark the store's payment as received (or not)."""
    if not doc.get("store_payment") or not frappe.db.exists(SP, doc.store_payment):
        return
    done = doc.docstatus == 1
    frappe.db.set_value(SP, doc.store_payment, {"received_in": doc.name if done else "",
                                                "transfer_status": "Completed" if done else "Pending"}, update_modified=False)
    frappe.db.set_value(CP, doc.name, "transfer_status", "Completed" if done else "Pending", update_modified=False)


def _preview(customer, amount):
    """The sales invoices this amount would clear, oldest first: [{name, outstanding, clears}]."""
    head = head_company()
    rows = frappe.get_all("Sales Invoice", filters={"customer": customer, "company": head, "docstatus": 1, "is_return": 0,
                                                    "outstanding_amount": [">", 0]},
                          fields=["name", "outstanding_amount", "posting_date"], order_by="posting_date asc, name asc")
    left, out = flt(amount), []
    for r in rows:
        take = min(left, flt(r.outstanding_amount))
        out.append({"name": r.name, "date": str(r.posting_date), "outstanding": flt(r.outstanding_amount), "clears": take})
        left -= take
    return out


@frappe.whitelist(methods=["GET"])
def pending():
    """RG Spare's Receive Payment: the store payments waiting to be received, each with the invoices it would clear."""
    frappe.has_permission(CP, "read", throw=True)
    rows = frappe.get_all(CP, filters={"docstatus": 0, "store_payment": ["is", "set"]},
                          fields=["name", "customer", "amount", "payment_date", "store_payment"], order_by="creation asc")
    for r in rows:
        r["invoices"] = _preview(r.customer, r.amount)
    return rows


@frappe.whitelist(methods=["GET"])
def preview(customer: str, amount: float):
    frappe.has_permission(CP, "read", throw=True)
    return _preview(customer, amount)


def customer_payment_conditions(user=None):
    """Only the head store's logins see Customer Payments (a store's own draft is not for the store to see)."""
    user = user or frappe.session.user
    from sarkarneel531_erp.vibe_parts.company_stores import user_company

    if user == "Administrator" or "System Manager" in frappe.get_roles(user) or user_company(user) == head_company():
        return ""
    return "1=0"
