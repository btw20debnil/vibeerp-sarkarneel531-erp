"""Tax leftovers (RG Spare charges no tax): the e-Waybill switch of India Compliance, the e-Waybill status on sales
invoices and the tax and tax-total fields on stock entries. Screen and print only; runs after every migrate."""

import frappe

# doctype -> fields to hide; sections have no value, so they only need "hidden"
SECTIONS = {"Stock Entry": ["section_break_taxes", "section_break_total"]}
FIELDS = {
    "Sales Invoice": ["e_waybill_status"],
    "Stock Entry": ["tax_category", "taxes_and_charges", "taxes", "total_taxes", "base_grand_total", "ewaybill"],
    "Stock Entry Detail": ["item_tax_template"],
}
VALUE_SETTERS = [
    ("hidden", "1", "Check"),
    ("print_hide", "1", "Check"),
    ("in_list_view", "0", "Check"),
    ("in_standard_filter", "0", "Check"),
    ("depends_on", "eval:false", "Data"),
]


def _e_waybill_off():
    """The standard India Compliance setting: with it off, no e-Waybill buttons are added."""
    if not frappe.db.exists("DocType", "GST Settings"):
        return
    if not frappe.get_meta("GST Settings").has_field("enable_e_waybill"):
        return
    if frappe.db.get_single_value("GST Settings", "enable_e_waybill"):
        frappe.db.set_single_value("GST Settings", "enable_e_waybill", 0)


def apply():
    from sarkarneel531_erp.setup.install import _apply_setters

    setters = [(dt, name, "hidden", "1", "Check") for dt, names in SECTIONS.items() for name in names]
    setters += [(dt, name, *setter) for dt, names in FIELDS.items() for name in names for setter in VALUE_SETTERS]
    _apply_setters(setters)
    _e_waybill_off()
    for doctype in FIELDS:
        frappe.clear_cache(doctype=doctype)
