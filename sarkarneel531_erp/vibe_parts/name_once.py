"""The item code and item name are always the same here, so a user sees the name once. The item code box stays
(it is what picks the item and what import uses) and is labelled "Item Name"; the duplicate name text is hidden.
On a saved Item form, where ERPNext no longer shows the code box, the name is shown read-only at the top, above the
alias table. Nothing is renamed or removed in the database, existing records are not touched."""

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from sarkarneel531_erp.vibe_parts.setters import make_property_setter

LINE_DOCTYPES = [
    "Quotation Item", "Sales Order Item", "Delivery Note Item", "Sales Invoice Item", "POS Invoice Item",
    "Purchase Order Item", "Purchase Receipt Item", "Purchase Invoice Item", "Stock Entry Detail",
    "Material Request Item", "Purchase Receipt Item Supplied", "Packed Item", "Pick List Item",
    "Stock Reconciliation Item", "Item Price", "Bin", "Stock Ledger Entry",
]
LABEL = "Item Name"
# A4 prints: one Item Name column (the "Billed as" name when there is one), no separate code column
PRINTS = ["Sales Invoice", "Sales Order", "Quotation", "Delivery Note", "Purchase Invoice", "Purchase Order", "Purchase Receipt"]
PRINT_SUFFIX = " A4"

PRINT_HTML = """<div style="font-size:12px">
<h3 style="margin-bottom:4px">{{ _(doc.doctype) }} {{ doc.name }}</h3>
<table style="width:100%;margin-bottom:8px"><tr>
<td>{% if doc.get("supplier_name") %}{{ _("Supplier") }}{% else %}{{ _("Customer") }}{% endif %}:
<b>{{ doc.get("customer_name") or doc.get("supplier_name") or doc.get("party_name") or "" }}</b></td>
<td style="text-align:right">{{ _("Date") }}: {% if doc.get("posting_date") %}{{ doc.get_formatted("posting_date") }}{% elif doc.get("transaction_date") %}{{ doc.get_formatted("transaction_date") }}{% endif %}</td>
</tr></table>
<table style="width:100%;border-collapse:collapse" border="1" cellpadding="4">
<thead><tr><th>{{ _("Sr") }}</th><th>{{ _("Item Name") }}</th><th style="text-align:right">{{ _("Quantity") }}</th><th>{{ _("per") }}</th><th style="text-align:right">{{ _("Rate") }}</th><th style="text-align:right">{{ _("Amount") }}</th></tr></thead>
<tbody>
{% for row in doc.items %}
<tr><td>{{ loop.index }}</td><td>{{ row.get("custom_billed_as") or row.item_code }}{% if row.get("custom_line_description") %}<br><small>{{ row.custom_line_description }}</small>{% endif %}</td>
<td style="text-align:right">{{ row.get_formatted("qty", doc) }}</td><td>{{ row.uom or row.stock_uom or "" }}</td>
<td style="text-align:right">{{ row.get_formatted("rate", doc) }}</td><td style="text-align:right">{{ row.get_formatted("amount", doc) }}</td></tr>
{% endfor %}
</tbody></table>
<table style="width:100%;margin-top:8px"><tr><td style="text-align:right">
{% if doc.get("grand_total") is not none %}<b>{{ _("Grand Total") }}: {{ doc.get_formatted("grand_total") }}</b>{% endif %}
{% if doc.get("outstanding_amount") %}<br>{{ _("Due") }}: {{ doc.get_formatted("outstanding_amount") }}{% endif %}
</td></tr></table>
{% if doc.get("remarks") %}<p>{{ doc.remarks }}</p>{% endif %}
</div>"""


def _set(dt, field, prop, value, typ):
    make_property_setter(dt, field, prop, value, typ, validate_fields_for_doctype=False)


def _prints():
    for dt in PRINTS:
        name = dt + PRINT_SUFFIX
        values = {"doc_type": dt, "print_format_type": "Jinja", "custom_format": 1, "standard": "No", "html": PRINT_HTML,
                  "disabled": 0, "default_print_language": "en"}
        if frappe.db.exists("Print Format", name):
            doc = frappe.get_doc("Print Format", name)
            doc.update(values)
            doc.save(ignore_permissions=True)
        else:
            frappe.get_doc({"doctype": "Print Format", "name": name, **values}).insert(ignore_permissions=True)
        make_property_setter(dt, None, "default_print_format", name, "Data", for_doctype=True, validate_fields_for_doctype=False)


def apply():
    for dt in LINE_DOCTYPES + ["Item"]:
        if not frappe.db.exists("DocType", dt):
            continue
        meta = frappe.get_meta(dt)
        if not (meta.has_field("item_code") and meta.has_field("item_name")):
            continue
        _set(dt, "item_code", "label", LABEL, "Data")
        _set(dt, "item_name", "hidden", "1", "Check")
        _set(dt, "item_name", "reqd", "0", "Check")
        _set(dt, "item_name", "in_list_view", "0", "Check")
        _set(dt, "item_name", "in_standard_filter", "0", "Check")
        _set(dt, "item_name", "print_hide", "1", "Check")
        _set(dt, "item_name", "report_hide", "1", "Check")
        if dt == "Item":
            # the list's title and its one filter box are the Item Name (the code); no second copy of it
            _set(dt, "item_code", "in_list_view", "0", "Check")
            _set(dt, "item_code", "in_standard_filter", "0", "Check")
            _set(dt, "item_code", "bold", "1", "Check")
    # Item form: a saved item no longer shows the code box, so show the name there, read-only, above the alias table.
    # A new item shows only the code box ("Item Name"), so the name stays out of the way until it is saved.
    _set("Item", "item_name", "hidden", "0", "Check")
    _set("Item", "item_name", "read_only", "1", "Check")
    _set("Item", "item_name", "bold", "1", "Check")
    _set("Item", "item_name", "depends_on", "eval:!doc.__islocal", "Data")
    # Item: the title is the item code box ("Item Name"); the dropdown shows the group, not the aliases
    # (aliases are found by the alias side panel)
    make_property_setter("Item", None, "title_field", "item_code", "Data", for_doctype=True, validate_fields_for_doctype=False)
    make_property_setter("Item", None, "search_fields", "item_group,customer_code", "Data",
                         for_doctype=True, validate_fields_for_doctype=False)
    # A sheet with the column "Item Code" is read into the code box (the box is labelled "Item Name" now)
    create_custom_fields({"Item": [{
        "fieldname": "custom_item_code_import", "label": "Item Code", "fieldtype": "Data", "insert_after": "item_name",
        "hidden": 1, "no_copy": 1, "print_hide": 1, "report_hide": 1,
        "description": "Only used by Data Import: a column named Item Code lands here and is moved into the item name.",
    }]}, update=True)
    _prints()
    frappe.clear_cache()


def fill_item_name(doc, method=None):
    """Item: one box is enough. The hidden name is filled from the code (the standard also does this on save)."""
    if not doc.get("item_code") and doc.get("custom_item_code_import"):
        doc.item_code = doc.custom_item_code_import
    if doc.get("item_code") and not doc.get("item_name"):
        doc.item_name = doc.item_code
    doc.custom_item_code_import = None
