"""Gives the Store B / Store C credit invoices that were submitted before the inter-store entries existed their linked
entry, so every store's books follow the same rule. Safe to run again: an invoice that has its entry is skipped, and
nothing is done on a site that has no Inter-Store Current Account."""

import frappe

from sarkarneel531_erp.vibe_parts.customer_ledger_store import LEDGER_FOR, LEDGER_STORE
from sarkarneel531_erp.vibe_parts.inter_store import ACCOUNT_NAME, on_invoice_submit


def setup():
    if not frappe.db.exists("Account", {"account_name": ACCOUNT_NAME, "is_group": 0}):
        return
    names = frappe.get_all(
        "Sales Invoice",
        filters={"docstatus": 1, "cost_center": LEDGER_STORE, "store": ["in", list(LEDGER_FOR)]},
        order_by="posting_date asc, creation asc",
        pluck="name",
    )
    for name in names:
        on_invoice_submit(frappe.get_doc("Sales Invoice", name))
