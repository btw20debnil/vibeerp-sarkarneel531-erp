"""A store user sees only their own store's stock.

A store login, RG Spare's included, can read stock quantities (the Bin list and the Alt+S Stock Query) only for its own
store's warehouse. The Administrator and System Managers see every store. A bill already takes its stock only from the user's own store
(credit_sale_store.py). Same convention as the other scopes: has_permission must return True or False, never None."""

import frappe

from sarkarneel531_erp.vibe_parts.sales_scope import _my_store

DOCTYPE = "Bin"


def my_warehouse(user=None):
    """The warehouse a store login is limited to, or None when the user may see every store (Administrator, System Manager)."""
    from sarkarneel531_erp.vibe_parts.company_stores import store_of, user_company
    from sarkarneel531_erp.vibe_parts.store_sharing import my_store

    user = user or frappe.session.user
    return _my_store(user) or (store_of(user_company(user)) if my_store(user) else None)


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
