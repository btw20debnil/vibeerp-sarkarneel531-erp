"""Purchase Order lines (RG Spare): the table shows Item, Billed as, Description, Quantity, Rate and Amount. Unit and
Warehouse are left out of the table (they are still on the line's own form; the warehouse comes from the order).
Description is a plain one-line box, so it is typed like the other boxes (Enter and Tab move on at once). ERPNext's own
description box is rich text: whatever is typed here becomes the line's description when the order is saved, so the
printout shows it. Safe to run again."""
import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

from sarkarneel531_erp.vibe_parts.setters import make_property_setter

DT = "Purchase Order Item"
FIELD = "custom_line_description"
COLUMNS = {"item_code": 2, "custom_billed_as": 2, FIELD: 2, "qty": 1, "rate": 2, "amount": 1}


def setup():
    create_custom_fields({DT: [{"fieldname": FIELD, "label": "Description", "fieldtype": "Data", "insert_after": "custom_billed_as"
                                if frappe.get_meta(DT).has_field("custom_billed_as") else "item_code",
                                "in_list_view": 1, "columns": COLUMNS[FIELD], "no_copy": 0}]}, update=True)
    for field in ("uom", "warehouse"):
        make_property_setter(DT, field, "in_list_view", "0", "Check", validate_fields_for_doctype=False)
    meta = frappe.get_meta(DT)
    for field, width in COLUMNS.items():
        if meta.has_field(field) and field != FIELD:
            make_property_setter(DT, field, "columns", str(width), "Int", validate_fields_for_doctype=False)
    frappe.clear_cache(doctype=DT)


def copy_description(doc, method=None):
    """Purchase Order before_validate: a typed description becomes the line's description."""
    for row in doc.get("items") or []:
        text = (row.get(FIELD) or "").strip()
        if text and text != (row.get("description") or "").strip():
            row.description = frappe.utils.escape_html(text)
