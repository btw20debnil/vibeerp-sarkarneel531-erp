"""A store user sees only the journal entries that touch their own store.

A user linked to a store (user_store: the counter / POS Profile they belong to) can list and open only the Journal Entries
that have at least one row on that store's cost centre. So a RG Panel login sees the transfer entry made in RG Panel, not the
matching entry made in RG Spare. A user with no store (the owner, managers) and RG Spare see everything. A new entry that has
no rows yet is not blocked.

This Frappe treats a has_permission hook that returns None as REFUSED, so it must return True or False."""

import frappe

from sarkarneel531_erp.vibe_parts.credit_sale_store import user_store
from sarkarneel531_erp.vibe_parts.customer_ledger_store import ledger_store


def _company():
    from sarkarneel531_erp.vibe_parts.company_stores import user_company

    return user_company()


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
    if any(r.get("cost_center") == store for r in rows):
        return True
    if doc.is_new():
        # a new entry from the journal screen: its lines get the store cost centre in before_validate
        # (journal_ledger.fill), which runs after this check. Allowed while no line names another cost centre.
        default = frappe.get_cached_value("Company", doc.get("company"), "cost_center") if doc.get("company") else None
        return all(not r.get("cost_center") or r.get("cost_center") == default for r in rows)
    return False
