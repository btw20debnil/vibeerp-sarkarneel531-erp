"""A store user sees only their own store's sales invoices.

A user linked to Store B or Store C can list and open only the Sales Invoices sold at their store (the Store column, the
stock warehouse or the cost centre is their store) and, for the store itself, the invoices Store A raised on it when it
sent stock (the customer is named like the store). Store A, which holds the consolidated customer ledger and enters the
customers' payments, sees every store's sales invoices, like the owner and managers (users with no store).
A new invoice with nothing set yet is not blocked. Same convention as store_scope.py: has_permission must return
True or False, never None."""

import frappe

from sarkarneel531_erp.vibe_parts.credit_sale_store import user_store
from sarkarneel531_erp.vibe_parts.customer_ledger_store import ledger_store

DOCTYPE = "Sales Invoice"


def _company():
    return frappe.defaults.get_user_default("Company") or frappe.db.get_single_value("Global Defaults", "default_company")


def _my_store(user):
    store = user_store(_company(), user)
    return None if (not store or store == ledger_store()) else store


def invoice_conditions(user=None):
    user = user or frappe.session.user
    store = _my_store(user)
    if not store:
        return ""
    s = frappe.db.escape(store)
    short = frappe.db.escape(store.split(" - ")[0])
    t = f"`tab{DOCTYPE}`"
    return f"({t}.`store` = {s} or {t}.`set_warehouse` = {s} or {t}.`cost_center` = {s} or {t}.`customer` = {short})"


def invoice_has_permission(doc, ptype=None, user=None):
    """True when allowed, False for another store's invoice."""
    user = user or frappe.session.user
    store = _my_store(user)
    if not store:
        return True
    marks = [doc.get("store"), doc.get("set_warehouse"), doc.get("cost_center")]
    if not any(marks):
        return True
    return store in marks or doc.get("customer") == store.split(" - ")[0]
