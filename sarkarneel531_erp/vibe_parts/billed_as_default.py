"""Billed as is never empty: on save, every line with an item and no "Billed as" gets the item's own name.
Lines that already have a name (picked in the alias panel or on the counter) are left as they are."""

import frappe

PARENTS = ["Quotation", "Sales Order", "Delivery Note", "Sales Invoice", "POS Invoice",
           "Purchase Order", "Purchase Receipt", "Purchase Invoice"]


def fill(doc, method=None):
    if not frappe.get_meta(f"{doc.doctype} Item").has_field("custom_billed_as"):
        return
    for row in doc.get("items") or []:
        if row.get("item_code") and not row.get("custom_billed_as"):
            row.custom_billed_as = (row.get("item_name") or row.item_code)[:140]
