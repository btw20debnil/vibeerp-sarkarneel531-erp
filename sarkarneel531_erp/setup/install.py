"""Setup that must exist on every site this app is installed on: custom fields, property
setters and setup records. Runs after install and after every migrate, so it is safe to run
again (create-or-update)."""

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.custom.doctype.property_setter.property_setter import make_property_setter

# {"Sales Order": [{"fieldname": "technician", "label": "Technician", "fieldtype": "Link",
#                   "options": "Employee", "insert_after": "delivery_date", "reqd": 1}]}
CUSTOM_FIELDS: dict[str, list[dict]] = {}

# [("Sales Order", "delivery_date", "reqd", "1", "Check")]
PROPERTY_SETTERS: list[tuple[str, str, str, str, str]] = []


def after_migrate():
    create_custom_fields(CUSTOM_FIELDS, update=True)
    for doctype, field, prop, value, prop_type in PROPERTY_SETTERS:
        make_property_setter(doctype, field, prop, value, prop_type, validate_fields_for_doctype=False)
    from . import setup_data

    setup_data.apply()
    frappe.db.commit()
