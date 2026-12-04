"""Setup records the business needs on every site (branches, cost centres, warehouses, item
groups, roles...). Each entry is created if missing and left alone if it exists, so live
data is never overwritten."""

import frappe

# [{"doctype": "Branch", "branch": "Mumbai"}, ...] - include the field that names the record.
RECORDS: list[dict] = []


def apply():
    for rec in RECORDS:
        rec = dict(rec)
        doctype = rec["doctype"]
        meta = frappe.get_meta(doctype)
        key = (meta.autoname or "").replace("field:", "") if (meta.autoname or "").startswith("field:") else "name"
        name = rec.get(key) or rec.get("name")
        if name and frappe.db.exists(doctype, name):
            continue
        try:
            frappe.get_doc(rec).insert(ignore_permissions=True)
        except frappe.DuplicateEntryError:
            frappe.db.rollback()  # already there under its own naming rule
