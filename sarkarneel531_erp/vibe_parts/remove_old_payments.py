"""Removes the retired "Customer Payment" and "Supplier Payment" doctypes (and anything pointing at them) from a site.

Runs on every migrate and is safe to repeat: it does nothing once they are gone. Payment Entries and GL entries made
through them are NOT touched; only the wrapper documents, the doctypes and their loose metadata go.
"""

import json

import frappe

DOCTYPES = ["Customer Payment", "Supplier Payment"]


def _safe(fn, *a, **kw):
    try:
        fn(*a, **kw)
    except Exception:
        frappe.log_error(title="remove_old_payments", message=frappe.get_traceback())


def cleanup():
    for dt in DOCTYPES:
        _safe(_remove_doctype, dt)
        _safe(_remove_loose, dt)
    _safe(frappe.db.commit)
    _safe(frappe.clear_cache)


def _delete_all(doctype, filters):
    for name in frappe.get_all(doctype, filters=filters, pluck="name"):
        frappe.delete_doc(doctype, name, force=1, ignore_permissions=True, ignore_missing=True)


def _remove_doctype(dt):
    if frappe.db.exists("DocType", dt):
        meta = frappe.get_meta(dt)
        children = [df.options for df in meta.get_table_fields() if df.options]
        # the wrapper documents (and their child rows) go; the submitted rows are not cancelled, so no ledger changes
        if frappe.db.table_exists(dt):
            frappe.db.delete(dt)
            for child in children:
                if frappe.db.table_exists(child):
                    frappe.db.delete(child)
        frappe.delete_doc("DocType", dt, force=1, ignore_permissions=True, ignore_missing=True)
        for child in children:
            if frappe.db.exists("DocType", child) and frappe.db.get_value("DocType", child, "istable"):
                frappe.delete_doc("DocType", child, force=1, ignore_permissions=True, ignore_missing=True)
    if frappe.db.table_exists(dt):
        frappe.db.sql_ddl(f"drop table if exists `tab{dt}`")


def _remove_loose(dt):
    _delete_all("Custom Field", {"dt": dt})
    _delete_all("Property Setter", {"doc_type": dt})
    _delete_all("Client Script", {"dt": dt})
    _delete_all("Server Script", {"reference_doctype": dt})
    _delete_all("Custom DocPerm", {"parent": dt})
    _delete_all("Report", {"ref_doctype": dt})
    _delete_all("Print Format", {"doc_type": dt})
    _delete_all("Number Card", {"document_type": dt})
    _delete_all("Dashboard Chart", {"document_type": dt})
    _delete_all("Notification", {"document_type": dt})
    _delete_all("Workflow", {"document_type": dt})
    # workspace shortcuts / links pointing at the doctype
    for child in ("Workspace Shortcut", "Workspace Link", "Workspace Quick List"):
        field = "document_type" if child == "Workspace Quick List" else "link_to"
        if frappe.db.table_exists(child):
            frappe.db.delete(child, {field: dt})
    frappe.db.delete("Workspace Link", {"dependencies": dt})
    # Voucher Type style Select options on other forms are code, not data; nothing to do. Doc links / versions / comments:
    frappe.db.delete("Deleted Document", {"deleted_doctype": dt})
    frappe.db.delete("DocShare", {"share_doctype": dt})
    frappe.db.delete("Version", {"ref_doctype": dt})
    frappe.db.delete("Comment", {"reference_doctype": dt})
    frappe.db.delete("Singles", {"doctype": dt})
    # Workspace content (JSON blocks) naming the doctype
    for ws in frappe.get_all("Workspace", filters={"content": ["like", f"%{dt}%"]}, fields=["name", "content"]):
        try:
            blocks = json.loads(ws.content or "[]")
            keep = [b for b in blocks if dt not in json.dumps(b)]
            if len(keep) != len(blocks):
                frappe.db.set_value("Workspace", ws.name, "content", json.dumps(keep), update_modified=False)
        except Exception:
            pass
