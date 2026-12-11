"""Supplier form, RG Spare: only the Supplier Name is shown. Every other field, section and tab of the
Supplier form is hidden (also from the list columns and the list filters). Required fields that are hidden
keep a default so a supplier saves with just its name: Supplier Type stays Company (its own default) and
GST Category gets Unregistered (the business charges no GST). The tab, section and column that hold the
Supplier Name stay visible."""

import frappe
from frappe.custom.doctype.property_setter.property_setter import make_property_setter

DT = "Supplier"
KEEP = "supplier_name"
DEFAULTS = {"gst_category": "Unregistered"}
LAYOUT = {"Tab Break", "Section Break", "Column Break"}


def _setter(field, prop, value, prop_type):
    make_property_setter(DT, field, prop, value, prop_type, validate_fields_for_doctype=False)


def apply():
    try:
        fields = frappe.get_meta(DT).fields
        # the tab, section and column the name sits in stay visible
        holders = set()
        tab = section = column = None
        for df in fields:
            if df.fieldtype == "Tab Break":
                tab, section, column = df.fieldname, None, None
            elif df.fieldtype == "Section Break":
                section, column = df.fieldname, None
            elif df.fieldtype == "Column Break":
                column = df.fieldname
            elif df.fieldname == KEEP:
                holders = {f for f in (tab, section, column) if f}
                break
        for df in fields:
            name = df.fieldname
            if not name or name == KEEP or name in holders:
                continue
            _setter(name, "hidden", "1", "Check")
            if df.fieldtype in LAYOUT:
                continue
            if df.in_list_view:
                _setter(name, "in_list_view", "0", "Check")
            if df.in_standard_filter:
                _setter(name, "in_standard_filter", "0", "Check")
            if name in DEFAULTS:
                _setter(name, "default", DEFAULTS[name], "Text")
            if df.reqd and not (df.default or name in DEFAULTS):
                _setter(name, "reqd", "0", "Check")
    except Exception:
        frappe.log_error(title="Supplier form setup failed")
        raise
