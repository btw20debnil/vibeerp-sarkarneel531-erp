"""Purchases for RG Spare and RG Panel (direct from the supplier): a user who belongs to a store buys for that store.

On a Purchase Order and a Purchase Invoice made by such a user (linked to the store's counter / POS Profile, else their
default warehouse, the same rule as credit sales) the store is set by itself on the bill and on every line, whatever is
typed, and the invoice has Update Stock on so the goods come into that store. A user with no store (the owner) chooses
the store as before: nothing is forced and nothing is refused. Returns, and invoices made from a Purchase Receipt, are
left alone. ERPNext posts the stock and ledger entries itself; nothing is written directly."""

import frappe

from sarkarneel531_erp.vibe_parts.credit_sale_store import user_store


def _applies(doc):
    if doc.docstatus != 0 or doc.get("is_return") or not doc.get("items"):
        return False
    return not any(r.get("purchase_receipt") or r.get("pr_detail") for r in doc.items)


def apply(doc, method=None):
    if not _applies(doc):
        return
    store = user_store(doc.company)
    if not store:
        return
    doc.set_warehouse = store
    if doc.doctype == "Purchase Invoice":
        doc.update_stock = 1
    for row in doc.items:
        row.warehouse = store


@frappe.whitelist(methods=["GET"])
def my_store(company: str):
    """Read-only: the store the current user buys for, for a new purchase bill."""
    frappe.has_permission("Purchase Order", "read", throw=True)
    return user_store(company)
