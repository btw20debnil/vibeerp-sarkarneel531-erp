"""Setup that must exist on every site this app is installed on: custom fields, property
setters and setup records. Runs after install and after every migrate, so it is safe to run
again (create-or-update)."""

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.custom.doctype.property_setter.property_setter import make_property_setter

CUSTOM_FIELDS: dict[str, list[dict]] = {
    "POS Closing Entry": [
        {"fieldname": "cash_count_section", "label": "Cash Count", "fieldtype": "Section Break", "insert_after": "payment_reconciliation"},
        {"fieldname": "cash_denominations", "label": "Cash Denominations", "fieldtype": "Table", "options": "Cash Denomination Count", "insert_after": "cash_count_section"},
        {"fieldname": "counted_cash_total", "label": "Counted cash total", "fieldtype": "Currency", "insert_after": "cash_denominations", "description": "Filled from the denominations if you list them, else type the counted cash"},
        {"fieldname": "difference_vs_expected_cash", "label": "Difference vs expected cash", "fieldtype": "Currency", "read_only": 1, "insert_after": "counted_cash_total"},
    ],
    "Item": [
        # Item Group and Main group on one row: a section around them with a column between
        {"fieldname": "vibe_group_row", "fieldtype": "Section Break", "insert_after": "custom_alias_search"},
        {"fieldname": "vibe_group_col", "fieldtype": "Column Break", "insert_after": "item_group"},
        {
            "fieldname": "main_group",
            "label": "Main group",
            "fieldtype": "Link",
            "options": "Item Group",
            "insert_after": "vibe_group_col",
            "read_only": 0,  # kept editable so it shows when empty; the form locks the box, the server fills it
            "in_list_view": 1,
            "in_standard_filter": 1,
            "allow_in_quick_entry": 1,  # shown in ERPNext's new-item pop-up
            "search_index": 1,
            "description": "The group under the store group that holds the Item Group, filled by itself",
        },
        {"fieldname": "vibe_group_row_end", "fieldtype": "Section Break", "insert_after": "main_group"},
    ],
}

PROPERTY_SETTERS: list[tuple[str, str, str, str, str]] = [
    ("Sales Invoice", "remarks", "allow_on_submit", "1", "Check"),
    ("POS Invoice", "remarks", "allow_on_submit", "1", "Check"),
    ("Journal Entry", "user_remark", "label", "Narration", "Data"),
    # Customer Type is not used: hidden everywhere, every customer stays Company (its default)
    ("Customer", "customer_type", "hidden", "1", "Check"),
    ("Customer", "customer_type", "in_list_view", "0", "Check"),
    ("Customer", "customer_type", "in_standard_filter", "0", "Check"),
    ("Customer", "customer_type", "allow_in_quick_entry", "0", "Check"),
    # no GSTIN on customers (the business is not GST registered); hiding it also drops it from Add Customer
    ("Customer", "gstin", "hidden", "1", "Check"),
    ("Customer", "gstin", "in_list_view", "0", "Check"),
    ("Customer", "gstin", "in_standard_filter", "0", "Check"),
    # New-item pop-ups. The item list's Add Item (vibe_item_add_list.js): Item Name, aliases, Item Group, Main group.
    # ERPNext's own pop-up (from item boxes on bills) can't hold a table: Item Name, Item Group, Main group.
    # Maintain Stock and Allow Sales stay ticked on every new item (default 1) and are left out of the pop-ups.
    ("Item", "custom_alias_rows", "allow_in_quick_entry", "0", "Check"),
    ("Item", "is_stock_item", "allow_in_quick_entry", "0", "Check"),
    ("Item", "is_stock_item", "default", "1", "Text"),
    ("Item", "is_sales_item", "allow_in_quick_entry", "0", "Check"),
    ("Item", "is_sales_item", "default", "1", "Text"),
    ("Item", "is_fixed_asset", "allow_in_quick_entry", "0", "Check"),
]

# Applied last, after setup_data.apply(), which switches the sales invoice line columns on and off by its own list:
# the "per" (unit) column is not shown on the sales invoice lines (the unit is still on the line's own form).
# The Purchase Order items table has no "Required By" column: only the column goes, the field stays on the line's
# own form and is still filled in by ERPNext, so a purchase order saves as before.
LAST_SETTERS: list[tuple[str, str, str, str, str]] = [
    ("Sales Invoice Item", "uom", "in_list_view", "0", "Check"),
    ("Purchase Order Item", "schedule_date", "in_list_view", "0", "Check"),
]

RECEIPT = "Receipt 80mm"


def _apply_setters(setters):
    for doctype, field, prop, value, prop_type in setters:
        if field and not frappe.get_meta(doctype).has_field(field):
            continue
        make_property_setter(doctype, field, prop, value, prop_type, validate_fields_for_doctype=False)


def _counter_receipt():
    """The 80 mm receipt is the print format of the store counters (POS profiles); A4 invoices are untouched."""
    if not frappe.db.exists("Print Format", RECEIPT):
        return
    for profile in frappe.get_all("POS Profile", filters={"print_format": ["is", "not set"]}, pluck="name"):
        frappe.db.set_value("POS Profile", profile, "print_format", RECEIPT)


def after_migrate():
    create_custom_fields(CUSTOM_FIELDS, update=True)
    _apply_setters(PROPERTY_SETTERS)
    from . import setup_data

    setup_data.apply()
    from sarkarneel531_erp.vibe_parts import (
        cost_level,
        default_unit,
        main_group,
        name_once,
        no_tax_leftovers,
        supplier_simple,
    )

    cost_level.apply()  # after setup_data: its permlevel 1 setters on invoice lines are replaced by level 7
    name_once.apply()  # item code box labelled "Item Name", the duplicate name hidden
    no_tax_leftovers.apply()
    default_unit.apply()  # new items in Pcs
    supplier_simple.apply()  # supplier form: only the name (after the tax hiding, so it has the last word)
    main_group.backfill()  # items made before the Main group field get theirs
    _counter_receipt()
    _apply_setters(LAST_SETTERS)  # last, so nothing above switches the column back on
    frappe.db.commit()
