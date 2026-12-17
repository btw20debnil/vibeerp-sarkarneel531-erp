"""A "Store" column in the General Ledger.

ERPNext's own Accounting Dimension feature adds a Store field to the vouchers and carries it onto every ledger line, where
the General Ledger shows it as a column you can filter by. It names the store a ledger line came from: the store a credit
sale was sold at, or the store that sent cash to RG Spare.
ERPNext normally adds those fields in a background job, which did not run here and left the dimension without its fields
(sales then failed with "Unknown column store"). So setup makes the dimension if missing and then creates its fields
itself, right now, on every document type ERPNext lists for it. Safe to run again: it only fills what is missing."""

import frappe

LABEL = "Store"


def setup():
    from erpnext.accounts.doctype.accounting_dimension.accounting_dimension import (
        make_dimension_in_accounting_doctypes,
    )

    name = frappe.db.exists("Accounting Dimension", {"label": LABEL})
    if name:
        dim = frappe.get_doc("Accounting Dimension", name)
    else:
        dim = frappe.new_doc("Accounting Dimension")
        dim.document_type = "Warehouse"
        dim.label = LABEL
        dim.insert(ignore_permissions=True)
    make_dimension_in_accounting_doctypes(dim)
    frappe.db.commit()
    frappe.clear_cache()
