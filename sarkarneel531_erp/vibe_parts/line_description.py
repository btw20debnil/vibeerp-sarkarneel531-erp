"""A Description box on the lines of Sales Orders, Sales Invoices, Purchase Orders and Purchase Invoices (RG Spare).

The tables show Item, Billed as, Description, Quantity, Rate and Amount; on Purchase Orders Unit and Warehouse are left
out of the table (they stay on the line's own form; the warehouse comes from the order). Description is a plain one-line
box, so it is typed like the other boxes (Enter and Tab move on at once). ERPNext's own description is rich text: whatever
is typed here becomes the line's description when the document is saved, so it is printed under the item. An invoice
made from an order brings the order's descriptions with it (same box name). Safe to run again."""
import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

from sarkarneel531_erp.vibe_parts.setters import make_property_setter

PARENTS = ["Sales Order", "Sales Invoice", "Purchase Order", "Purchase Invoice"]
FIELD = "custom_line_description"
COLUMNS = {"item_code": 2, "custom_billed_as": 2, FIELD: 2, "qty": 1, "rate": 2, "amount": 1}  # 10 = a full row
NOT_IN_TABLE = {"Purchase Order Item": ["uom", "warehouse"]}


def setup():
    for parent in PARENTS:
        dt = f"{parent} Item"
        meta = frappe.get_meta(dt)
        after = "custom_billed_as" if meta.has_field("custom_billed_as") else "item_code"
        create_custom_fields({dt: [{"fieldname": FIELD, "label": "Description", "fieldtype": "Data", "insert_after": after,
                                    "in_list_view": 1, "columns": COLUMNS[FIELD]}]}, update=True)
        for field in NOT_IN_TABLE.get(dt, []):
            make_property_setter(dt, field, "in_list_view", "0", "Check", validate_fields_for_doctype=False)
        for field, width in COLUMNS.items():
            if field != FIELD and meta.has_field(field):
                make_property_setter(dt, field, "columns", str(width), "Int", validate_fields_for_doctype=False)
        frappe.clear_cache(doctype=dt)


def copy_description(doc, method=None):
    """before_validate: a typed description becomes the line's description."""
    for row in doc.get("items") or []:
        text = (row.get(FIELD) or "").strip()
        if text and text != (row.get("description") or "").strip():
            row.description = frappe.utils.escape_html(text)
