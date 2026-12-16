"""Order to Cash sheet: what a customer owes is kept in Store A's ledger, even for a sale made at Store B or Store C.

A credit sale (desk Sales Invoice) made from Store B or Store C takes the stock out of that store and counts the sale and
its cost in that store's profit (the line cost centres stay the store's), but the amount the customer owes is posted in
Store A's ledger under the same customer: the invoice's own cost centre is Store A, its remarks say "Sold at Store C"
(or Store B), and its Store column (the ledger's Store dimension) says which store, so the ledger entry names the store.
A credit note (return) of such an invoice follows the same rule, so the return reduces what the customer owes Store A.
When the invoice is submitted, inter_store.py makes the matching inter-store entry, so the selling store shows the amount
as due from Store A and Store A shows it as payable to that store.
Store A's own sales, sales to another store (the In transit flow), counter bills keep their own books (they only get the
Store column filled with the store that sold). It runs again when the invoice is submitted, because the store cost
centre step runs then too and would put the invoice back on the store. ERPNext does the posting.
The daily cash a store hands over is entered at Store A with Receive Payment ("Cash sent by store")."""

import frappe
from frappe import _

from sarkarneel531_erp.vibe_parts.credit_sale_store import _stores

LEDGER_STORE = "Store A - RGS"
LEDGER_FOR = {"Store B - RGS", "Store C - RGS"}


def _short(name):
    return (name or "").split(" - ")[0]


def _is_credit_sale(doc):
    if doc.docstatus == 2 or doc.get("is_pos") or doc.get("is_return") or doc.get("is_consolidated"):
        return False
    rows = doc.get("items") or []
    return bool(rows) and not any(r.get("delivery_note") or r.get("dn_detail") for r in rows)


def _returned_store(doc):
    """The store (Store B or Store C) whose credit sale this credit note returns, else None."""
    if doc.docstatus == 2 or not doc.get("is_return") or not doc.get("return_against") or doc.get("is_pos") or doc.get("is_consolidated"):
        return None
    first = frappe.db.get_value("Sales Invoice", doc.return_against, ["store", "cost_center"], as_dict=True)
    if first and first.store in LEDGER_FOR and first.cost_center == LEDGER_STORE:
        return first.store
    return None


def _note(doc, text):
    remarks = doc.get("remarks") or ""
    if text not in remarks:
        doc.remarks = f"{remarks}\n{text}".strip() if remarks and remarks != "No Remarks" else text


def apply(doc, method=None):
    stores = _stores(doc.company)
    if LEDGER_STORE not in stores:
        return
    back = _returned_store(doc)
    if back:
        if doc.meta.has_field("store"):
            doc.store = back
        doc.cost_center = LEDGER_STORE
        _note(doc, _("Return of a sale at {0}").format(_short(back)))
        return
    if not _is_credit_sale(doc):
        return
    store = doc.get("set_warehouse")
    if store in stores and doc.meta.has_field("store"):
        doc.store = store
    if store not in LEDGER_FOR:
        return
    if doc.get("customer") in {_short(s) for s in stores}:
        return  # a sale to another store follows the In transit flow
    doc.cost_center = LEDGER_STORE
    _note(doc, _("Sold at {0}").format(_short(store)))


def transfer_store(doc):
    """The store whose customer dues this submitted invoice (or credit note) moved to Store A, else None."""
    if doc.docstatus != 1 or doc.get("is_pos") or doc.get("is_consolidated"):
        return None
    store = doc.get("store")
    if store in LEDGER_FOR and doc.get("cost_center") == LEDGER_STORE:
        return store
    return None
