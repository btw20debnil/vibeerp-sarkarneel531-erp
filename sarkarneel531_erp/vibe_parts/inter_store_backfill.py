"""Gives the Store B / Store C credit invoices that were booked in the selling store but have no transfer entries yet
their two linked entries, so every store's books follow the same rule. Safe to run again: a side that already has its
entry is skipped, and nothing is done on a site that has no Store A Current Account. An invoice whose store has no
Current Account yet is left alone and noted in the Error Log."""

import frappe

from sarkarneel531_erp.vibe_parts.customer_ledger_store import LEDGER_FOR, LEDGER_STORE, _short
from sarkarneel531_erp.vibe_parts.inter_store import on_invoice_submit


def setup():
    if not frappe.db.exists("Account", {"account_name": f"{_short(LEDGER_STORE)} Current Account", "is_group": 0}):
        return
    names = frappe.get_all(
        "Sales Invoice",
        filters={"docstatus": 1, "store": ["in", list(LEDGER_FOR)], "is_pos": 0},
        or_filters=[["cost_center", "=", "Store B - RGS"], ["cost_center", "=", "Store C - RGS"]],
        order_by="posting_date asc, creation asc",
        pluck="name",
    )
    for name in names:
        try:
            on_invoice_submit(frappe.get_doc("Sales Invoice", name))
        except frappe.ValidationError:
            frappe.log_error(title=f"Inter-store entries not made for {name}")
