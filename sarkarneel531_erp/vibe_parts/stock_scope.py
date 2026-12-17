"""A store user sees only their own store's stock.

A RG Shop-1 or RG Panel login can read stock quantities (the Bin list and the Alt+S Stock Query) only for their own store's
warehouse. RG Spare, which holds the main stock and the customer ledger, and users with no store (the owner, managers)
see every store, as for sales invoices (sales_scope.py). A bill already takes its stock only from the user's own store
(credit_sale_store.py). Same convention as the other scopes: has_permission must return True or False, never None."""

import frappe

from sarkarneel531_erp.vibe_parts.sales_scope import _my_store

DOCTYPE = "Bin"


def my_warehouse(user=None):
    """The warehouse a store login is limited to, or None when the user may see every store."""
    return _my_store(user or frappe.session.user)


def bin_conditions(user=None):
    store = my_warehouse(user)
    if not store:
        return ""
    return f"`tab{DOCTYPE}`.`warehouse` = {frappe.db.escape(store)}"


def bin_has_permission(doc, ptype=None, user=None):
    store = my_warehouse(user)
    if not store or not doc.get("warehouse"):
        return True
    return doc.warehouse == store
