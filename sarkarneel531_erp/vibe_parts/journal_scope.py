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
    user = user or frappe.session.user
    # the head store's side of an inter-store transfer is made by itself, and the selling store's own entry already shows
    # the sale, so the list leaves it out (the entry still opens from the ledger and the customer's statement)
    from sarkarneel531_erp.vibe_parts.inter_store import LEDGER_SIDE, LEG

    hide = "" if user == "Administrator" else f"ifnull(`tabJournal Entry`.`{LEG}`, '') != {frappe.db.escape(LEDGER_SIDE)}"
    store = _store(user)
    if not store:
        return hide
    mine = (
        "exists (select 1 from `tabJournal Entry Account` jea "
        f"where jea.parent = `tabJournal Entry`.name and jea.cost_center = {frappe.db.escape(store)})"
    )
    return f"{mine} and {hide}" if hide else mine


def entry_has_permission(doc, ptype=None, user=None):
    """True when allowed, False for an entry that has no row on the user's store."""
    store = _store(user or frappe.session.user)
    rows = doc.get("accounts") or []
    if not store or not rows:
        return True
    return any(r.get("cost_center") == store for r in rows)
