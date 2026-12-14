"""One lump-sum payment clears the oldest invoices first (FIFO).

A draft Payment Entry to a Supplier (Pay) or from a Customer (Receive) that has an amount and NO invoices picked gets the
party's open invoices filled in, oldest first (by invoice date, then entry order), until the amount is used up. Whatever is
left stays unallocated, as an advance. If anyone picked invoices by hand, nothing is touched. A payment made for a store
(its cost centre is a store) clears only that store's purchase invoices. ERPNext does the posting."""

import frappe
from frappe.utils import flt

_KIND = {
    ("Supplier", "Pay"): ("Purchase Invoice", "supplier"),
    ("Customer", "Receive"): ("Sales Invoice", "customer"),
}


def apply(doc, method=None):
    kind = _KIND.get((doc.get("party_type"), doc.get("payment_type")))
    if not kind or doc.docstatus != 0 or not doc.get("party") or doc.get("references"):
        return
    amount = flt(doc.get("paid_amount") if doc.payment_type == "Pay" else doc.get("received_amount"))
    if amount <= 0:
        return
    invoice_doctype, party_field = kind
    filters = {party_field: doc.party, "company": doc.company, "docstatus": 1, "outstanding_amount": [">", 0], "is_return": 0}
    if doc.payment_type == "Pay" and doc.get("cost_center"):
        filters["cost_center"] = doc.cost_center
    open_invoices = frappe.get_all(
        invoice_doctype,
        filters=filters,
        fields=["name", "posting_date", "due_date", "grand_total", "outstanding_amount"],
        order_by="posting_date asc, creation asc",
    )
    left = amount
    for inv in open_invoices:
        if left <= 0:
            break
        take = min(left, flt(inv.outstanding_amount))
        doc.append("references", {
            "reference_doctype": invoice_doctype,
            "reference_name": inv.name,
            "due_date": inv.due_date,
            "total_amount": inv.grand_total,
            "outstanding_amount": inv.outstanding_amount,
            "allocated_amount": take,
        })
        left -= take
