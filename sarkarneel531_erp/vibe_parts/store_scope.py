"""A store user sees only their own store's purchase invoices.

A user linked to a store (user_store: the counter / POS Profile they belong to) can list and open only the Purchase
Invoices whose cost centre is that store. A user with no store (the owner, managers) sees everything. A new invoice that
has no cost centre yet is not blocked (the store is set when it is saved). The Pay Supplier amount and the oldest-first
clearing for a store user also use only that store's invoices (supplier_payment.py, payment_fifo.py).

This Frappe treats a has_permission hook that returns None as REFUSED, so it must return True or False."""

import frappe

from sarkarneel531_erp.vibe_parts.credit_sale_store import user_store
from sarkarneel531_erp.vibe_parts.customer_ledger_store import ledger_store

DOCTYPE = "Purchase Invoice"


def _company():
    from sarkarneel531_erp.vibe_parts.company_stores import user_company

    return user_company()


def _my_store(user):
    """The store a login is limited to, or None for RG Spare (the head store), the owner and managers."""
    store = user_store(_company(), user)
    return None if (not store or store == ledger_store()) else store


def invoice_conditions(user=None):
    user = user or frappe.session.user
    store = _my_store(user)
    if not store:
        return ""
    return f"`tab{DOCTYPE}`.`cost_center` = {frappe.db.escape(store)}"


def invoice_has_permission(doc, ptype=None, user=None):
    """True when allowed, False for another store's invoice."""
    user = user or frappe.session.user
    store = _my_store(user)
    if not store or not doc.get("cost_center"):
        return True
    return doc.cost_center == store
