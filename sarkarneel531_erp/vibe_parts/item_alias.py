"""Ready-made part: other names (alias) for items (Viberp). ERPNext's own item search finds an item by any of them, typed
with or without spaces and special characters. Safe to run again."""
import re

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.custom.doctype.property_setter.property_setter import make_property_setter

SEARCH = "custom_alias_search"
LINES = ["Quotation Item", "Sales Order Item", "Delivery Note Item", "Sales Invoice Item", "POS Invoice Item",
         "Purchase Order Item", "Purchase Receipt Item", "Purchase Invoice Item"]
JOINERS = re.compile(r"[\s\-_./\\,()\[\]{}+&#*:;'\"|]+")


def search_text(aliases, *names):
    """What the search reads: each other name as written, and every name again without spaces and special characters."""
    given = [a.strip() for a in re.split(r"[\n;]+", aliases or "") if a.strip()]
    out, seen = [], set()
    for word in given + [JOINERS.sub("", t) for t in given + [n for n in names if n]]:
        if word and word.casefold() not in seen:
            seen.add(word.casefold())
            out.append(word)
    return " | ".join(out)


def fill(doc, method=None):
    doc.custom_alias_search = search_text(doc.get("custom_aliases"), doc.item_name, doc.item_code)


def setup():
    fields = {"Item": [
        {"fieldname": "custom_aliases", "label": "Other names (alias)", "fieldtype": "Small Text", "insert_after": "item_name",
         "description": "One per line. Typing any of them finds this item."},
        {"fieldname": SEARCH, "label": "Search names", "fieldtype": "Small Text", "insert_after": "custom_aliases", "hidden": 1,
         "read_only": 1, "no_copy": 1, "print_hide": 1},
    ]}
    for table in LINES:
        fields[table] = [{"fieldname": "custom_billed_as", "label": "Billed as", "fieldtype": "Autocomplete", "insert_after": "item_code",
                          "in_list_view": 1, "columns": 2}]
    create_custom_fields(fields, update=True)
    frappe.clear_cache(doctype="Item")
    have = [f.strip() for f in (frappe.get_meta("Item").search_fields or "").split(",") if f.strip()]
    if SEARCH not in have:
        make_property_setter("Item", None, "search_fields", ",".join(have + [SEARCH]), "Data", for_doctype=True, validate_fields_for_doctype=False)
    counter_search()
    for item in frappe.get_all("Item", filters={SEARCH: ["is", "not set"]}, fields=["name", "item_name", "item_code", "custom_aliases"]):
        frappe.db.set_value("Item", item.name, SEARCH, search_text(item.custom_aliases, item.item_name, item.item_code), update_modified=False)
    frappe.db.commit()
    frappe.clear_cache(doctype="Item")


def counter_search():
    """The Point of Sale screen searches only the fields listed in POS Settings."""
    if not frappe.db.exists("DocType", "POS Search Fields"):
        return
    if frappe.db.exists("POS Search Fields", {"parent": "POS Settings", "fieldname": SEARCH}):
        return
    rows = frappe.db.count("POS Search Fields", {"parent": "POS Settings"})
    frappe.get_doc({"doctype": "POS Search Fields", "parent": "POS Settings", "parenttype": "POS Settings", "parentfield": "pos_search_fields",
                    "idx": rows + 1, "fieldname": SEARCH, "field": "Search names"}).db_insert()
    frappe.clear_cache(doctype="POS Settings")
