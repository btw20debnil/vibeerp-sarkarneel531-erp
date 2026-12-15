"""Order to Cash sheet: what a customer owes is kept in Store A's ledger, even for a sale made at Store B or Store C.

A credit sale (desk Sales Invoice) made from Store B or Store C takes the stock out of that store and counts the sale and
its cost in that store's profit (the line cost centres stay the store's), but the amount the customer owes is posted in
Store A's ledger under the same customer: the invoice's own cost centre is Store A, its remarks say "Sold at Store C"
(or Store B), and its Store column (the ledger's Store dimension) says which store, so the ledger entry names the store.
Store A's own sales, sales to another store (the In transit flow), counter bills and returns keep their own books (they
only get the Store column filled with the store that sold). It runs again when the invoice is submitted, because the
store cost centre step runs then too and would put the invoice back on the store. ERPNext does the posting.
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


def apply(doc, method=None):
    if not _is_credit_sale(doc):
        return
    stores = _stores(doc.company)
    store = doc.get("set_warehouse")
    if store in stores and doc.meta.has_field("store"):
        doc.store = store
    if store not in LEDGER_FOR or LEDGER_STORE not in stores:
        return
    if doc.get("customer") in {_short(s) for s in stores}:
        return  # a sale to another store follows the In transit flow
    doc.cost_center = LEDGER_STORE
    note = _("Sold at {0}").format(_short(store))
    remarks = doc.get("remarks") or ""
    if note not in remarks:
        doc.remarks = f"{remarks}\n{note}".strip() if remarks and remarks != "No Remarks" else note
