"""Gives the Branch company's (RG Panel) credit invoices that were booked in its own books but have no transfer entries
yet their two linked entries, so every store's books follow the same rule. Safe to run again: a side that already has its
entry is skipped, and nothing is done on a site that has no Head company or no Branch company. An invoice whose
store party cannot be made is left alone and noted in the Error Log."""

import frappe

from sarkarneel531_erp.vibe_parts.company_stores import branch_companies
from sarkarneel531_erp.vibe_parts.inter_store import send_entries as on_invoice_submit


def setup():
    companies = branch_companies()
    if not companies:
        return
    names = frappe.get_all(
        "Sales Invoice",
        filters={"docstatus": 1, "company": ["in", companies], "is_pos": 0},
        order_by="posting_date asc, creation asc",
        pluck="name",
    )
    for name in names:
        try:
            on_invoice_submit(frappe.get_doc("Sales Invoice", name))
        except frappe.ValidationError:
            frappe.log_error(title=f"Inter-store entries not made for {name}")
