"""Notes and Description on a customer (Details tab, under Alias). They are shown under the customer wherever a customer is
picked (public/js/vibe_customer_card.js), in place of the credit status: this business does not use credit limits, so the
Credit & Overdue Limits table is hidden too. Safe to run again."""
import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

NOTES = "custom_customer_notes"
DESCRIPTION = "custom_customer_description"


def setup():
    create_custom_fields({"Customer": [
        {"fieldname": NOTES, "label": "Notes", "fieldtype": "Small Text", "insert_after": "alias"},
        {"fieldname": DESCRIPTION, "label": "Description", "fieldtype": "Small Text", "insert_after": NOTES},
    ]}, update=True)
    # credit limits are not used here: the Credit & Overdue Limits table is hidden
    from sarkarneel531_erp.vibe_parts.setters import make_property_setter

    for field in ("credit_limit_section", "credit_limits"):
        if frappe.get_meta("Customer").has_field(field):
            make_property_setter("Customer", field, "hidden", "1", "Check", validate_fields_for_doctype=False)
    frappe.clear_cache(doctype="Customer")
