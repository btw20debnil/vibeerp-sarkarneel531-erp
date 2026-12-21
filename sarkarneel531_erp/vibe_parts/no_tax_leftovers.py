"""Tax leftovers (RG Spare charges no tax): the tax and tax-total fields on stock entries. Screen and print only; runs after every migrate."""

import frappe

# doctype -> fields to hide; sections have no value, so they only need "hidden"
SECTIONS = {"Stock Entry": ["section_break_taxes", "section_break_total"]}
FIELDS = {
    "Stock Entry": ["tax_category", "taxes_and_charges", "taxes", "total_taxes", "base_grand_total"],
    "Stock Entry Detail": ["item_tax_template"],
}
VALUE_SETTERS = [
    ("hidden", "1", "Check"),
    ("print_hide", "1", "Check"),
    ("in_list_view", "0", "Check"),
    ("in_standard_filter", "0", "Check"),
    ("depends_on", "eval:false", "Data"),
]


def apply():
    from sarkarneel531_erp.setup.install import _apply_setters

    setters = [(dt, name, "hidden", "1", "Check") for dt, names in SECTIONS.items() for name in names]
    setters += [(dt, name, *setter) for dt, names in FIELDS.items() for name in names for setter in VALUE_SETTERS]
    _apply_setters(setters)
    for doctype in FIELDS:
        frappe.clear_cache(doctype=doctype)
