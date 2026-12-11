"""RG Spare counts its stock in pieces: the unit Pcs (whole numbers only) exists, and it is the default unit
for new items, so the item form and Upload items both give new items Pcs. Existing items keep their unit
(ERPNext does not allow changing it once an item has stock entries). A default unit the owner later picks
by hand, other than Nos, is left alone."""

import frappe

UNIT = "Pcs"


def apply():
    try:
        if not frappe.db.exists("UOM", UNIT):
            frappe.get_doc({"doctype": "UOM", "uom_name": UNIT, "must_be_whole_number": 1, "enabled": 1}).insert(
                ignore_permissions=True  # setup record made by migrate, no user session
            )
        if (frappe.db.get_single_value("Stock Settings", "stock_uom") or "Nos") == "Nos":
            settings = frappe.get_single("Stock Settings")
            settings.stock_uom = UNIT
            settings.save(ignore_permissions=True)  # setup made by migrate
    except Exception:
        frappe.log_error(title="Default unit Pcs setup failed")
        raise
