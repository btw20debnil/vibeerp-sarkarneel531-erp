"""One lump-sum payment clears the oldest invoices first (FIFO).

A draft Payment Entry to a Supplier (Pay) or from a Customer (Receive) that has an amount and NO invoices picked gets the
party's open invoices filled in, oldest first (by invoice date, then entry order), until the amount is used up. Whatever is
left stays unallocated, as an advance. If anyone picked invoices by hand, nothing is touched. A payment made for a store
(its cost centre is a store) clears only that store's purchase invoices. A customer's open transfer entries (RG Panel's
credit sales moved to RG Spare) are cleared like invoices, in date order. ERPNext does the posting."""

import frappe
from frappe.utils import flt

from sarkarneel531_erp.vibe_parts.inter_store import open_transfers

_KIND = {
    ("Supplier", "Pay"): ("Purchase Invoice", "supplier"),
    ("Customer", "Receive"): ("Sales Invoice", "customer"),
}
_TRANSFER_ENTRY = "Journal Entry"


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
        fields=["name", "posting_date", "creation", "due_date", "grand_total", "outstanding_amount"],
        order_by="posting_date asc, creation asc",
    )
    open_rows = [
        (inv.posting_date, inv.creation, invoice_doctype, inv.name, inv.due_date, inv.grand_total, flt(inv.outstanding_amount))
        for inv in open_invoices
    ]
    if invoice_doctype == "Sales Invoice":
        open_rows += [
            (e.posting_date, e.creation, _TRANSFER_ENTRY, e.name, e.posting_date, flt(e.open), flt(e.open))
            for e in open_transfers(doc.company, doc.party)
        ]
    open_rows.sort(key=lambda r: (r[0], r[1]))
    left = amount
    for _date, _created, ref_doctype, ref_name, due_date, total, open_amount in open_rows:
        if left <= 0:
            break
        take = min(left, open_amount)
        doc.append("references", {
            "reference_doctype": ref_doctype,
            "reference_name": ref_name,
            "due_date": due_date,
            "total_amount": total,
            "outstanding_amount": open_amount,
            "allocated_amount": take,
        })
        left -= take
