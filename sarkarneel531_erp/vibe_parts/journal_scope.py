"""A store user sees only the journal entries that touch their own store.

A user linked to a store (user_store: the counter / POS Profile they belong to) can list and open only the Journal Entries
that have at least one row on that store's cost centre. So a Store C login sees the transfer entry made in Store C, not the
matching entry made in Store A. A user with no store (the owner, managers) and Store A see everything. A new entry that has
no rows yet is not blocked.

This Frappe treats a has_permission hook that returns None as REFUSED, so it must return True or False."""

import frappe

from sarkarneel531_erp.vibe_parts.credit_sale_store import user_store
from sarkarneel531_erp.vibe_parts.customer_ledger_store import ledger_store


def _company():
    return frappe.defaults.get_user_default("Company") or frappe.db.get_single_value("Global Defaults", "default_company")


def _store(user):
    store = user_store(_company(), user)
    return None if (not store or store == ledger_store()) else store


def entry_conditions(user=None):
    store = _store(user or frappe.session.user)
    if not store:
        return ""
    return (
        "exists (select 1 from `tabJournal Entry Account` jea "
        f"where jea.parent = `tabJournal Entry`.name and jea.cost_center = {frappe.db.escape(store)})"
    )


def entry_has_permission(doc, ptype=None, user=None):
    """True when allowed, False for an entry that has no row on the user's store."""
    store = _store(user or frappe.session.user)
    rows = doc.get("accounts") or []
    if not store or not rows:
        return True
    return any(r.get("cost_center") == store for r in rows)
