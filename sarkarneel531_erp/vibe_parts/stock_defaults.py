"""Stock is kept by default: a new Purchase Invoice has Update Stock ticked, and a new Item has Maintain Stock ticked.
Only the starting tick changes; a person can still untick it for a service or an expense bill."""
from frappe.custom.doctype.property_setter.property_setter import make_property_setter

DEFAULTS = [("Purchase Invoice", "update_stock"), ("Item", "is_stock_item")]


def setup():
    for doctype, field in DEFAULTS:
        make_property_setter(doctype, field, "default", "1", "Text")
