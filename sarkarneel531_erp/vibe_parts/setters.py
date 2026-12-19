"""make_property_setter, but a setting that already has this value is left alone. Frappe's own deletes and makes the record
again each time, and every delete queues a background job: with this app's hundreds of settings one migrate could fill the
queue (Frappe stops at about 500 jobs)."""
import frappe
from frappe.custom.doctype.property_setter.property_setter import make_property_setter as _make
from frappe.utils import cstr


def make_property_setter(doctype, fieldname, property, value, property_type, for_doctype=False, **kwargs):
    have = frappe.get_all(
        "Property Setter",
        filters={"doc_type": doctype, "field_name": ["in", ["", None]] if for_doctype or not fieldname else fieldname,
                 "property": property, "row_name": ["in", ["", None]]},
        fields=["name", "value", "property_type"], limit=2,
    )
    if len(have) == 1 and cstr(have[0].value) == cstr(value) and cstr(have[0].property_type) == cstr(property_type):
        return None
    return _make(doctype, fieldname, property, value, property_type, for_doctype=for_doctype, **kwargs)
