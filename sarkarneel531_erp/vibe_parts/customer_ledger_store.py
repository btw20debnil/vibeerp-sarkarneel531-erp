"""Order to Cash sheet: a RG Panel credit sale is booked in that store's own books, then moved to RG Spare.

Each store is its own company (company_stores.py). A credit sale (desk Sales Invoice) made in a Branch company
(RG Panel) takes the stock out of that store and books the sale in that company's books: Customer debit, Sales credit,
cost and profit all on the selling store (the invoice's cost centre is the store, its Store column says which store, and
its remarks say "Sold at RG Panel").
When the invoice is submitted, inter_store.py makes the two linked transfer entries by itself, one in each company, so
the customer's dues move to RG Spare's books and the selling store is left with "due from RG Spare". A credit note
(return) of such an invoice carries the store and "Return of a sale at ..." in its remarks, and its transfer is the
reverse.
RG Shop-1 is not in this rule yet: its company has no Store role until its own rules are set up.
RG Spare's own sales, sales to another store (the In transit flow) and counter bills keep their own books (they only
get the Store column filled with the store that sold). ERPNext does the posting.
The daily cash a store hands over is entered at RG Spare with Receive Payment ("Cash sent by store")."""

import frappe
from frappe import _

from sarkarneel531_erp.vibe_parts.company_stores import branch_companies, head_company, is_branch, store_of
from sarkarneel531_erp.vibe_parts.credit_sale_store import _stores


def ledger_store():
    """The head company's store (RG Spare): where the customers' dues are kept."""
    head = head_company()
    return store_of(head) if head else None


def ledger_for():
    """The stores whose credit sales move to the head: the store of every Branch company."""
    return {s for s in (store_of(c) for c in branch_companies()) if s}


def _short(name):
    return (name or "").split(" - ")[0]


def _is_credit_sale(doc):
    if doc.docstatus == 2 or doc.get("is_pos") or doc.get("is_return") or doc.get("is_consolidated"):
        return False
    rows = doc.get("items") or []
    return bool(rows) and not any(r.get("delivery_note") or r.get("dn_detail") for r in rows)


def _returned_store(doc):
    """The store (RG Panel) whose credit sale this credit note returns, else None."""
    if doc.docstatus == 2 or not doc.get("is_return") or not doc.get("return_against") or doc.get("is_pos") or doc.get("is_consolidated"):
        return None
    first = frappe.db.get_value("Sales Invoice", doc.return_against, ["store", "cost_center"], as_dict=True)
    if first and first.store in ledger_for() and first.cost_center == first.store:
        return first.store
    return None


def _note(doc, text):
    remarks = doc.get("remarks") or ""
    if text not in remarks:
        doc.remarks = f"{remarks}\n{text}".strip() if remarks and remarks != "No Remarks" else text


def _sold_to_a_store(doc, stores):
    return doc.get("customer") in {_short(s) for s in stores}  # a sale to another store follows the In transit flow


def apply(doc, method=None):
    stores = _stores(doc.company)
    back = _returned_store(doc)
    if back:
        if doc.meta.has_field("store"):
            doc.store = back
        _note(doc, _("Return of a sale at {0}").format(_short(back)))
        return
    if not _is_credit_sale(doc):
        return
    store = doc.get("set_warehouse")
    if store in stores and doc.meta.has_field("store"):
        doc.store = store
    if store not in ledger_for() or _sold_to_a_store(doc, stores):
        return
    _note(doc, _("Sold at {0}").format(_short(store)))


def transfer_store(doc):
    """The store (RG Panel) whose customer dues this submitted invoice or credit note moves to RG Spare, else None."""
    if doc.docstatus != 1 or doc.get("is_pos") or doc.get("is_consolidated"):
        return None
    if not is_branch(doc.company):
        return None
    if doc.get("is_return"):
        return _returned_store(doc)
    store = doc.get("store")
    if store in ledger_for() and doc.get("cost_center") == store and _is_credit_sale(doc) and not _sold_to_a_store(doc, _stores(doc.company)):
        return store
    return None
