"""Ready-made part: other names (alias) for items (Viberp). ERPNext's own item search finds an item by any of them, typed
with or without spaces and special characters. The side panel on bills asks search_item_aliases. Safe to run again."""
import re

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.custom.doctype.property_setter.property_setter import make_property_setter

SEARCH = "custom_alias_search"
LINES = ["Quotation Item", "Sales Order Item", "Delivery Note Item", "Sales Invoice Item", "POS Invoice Item",
         "Purchase Order Item", "Purchase Receipt Item", "Purchase Invoice Item"]
JOINERS = re.compile(r"[\s\-_./\\,()\[\]{}+&#*:;'\"|]+")


def _norm(s):
    return JOINERS.sub("", (s or "").lower())


def _score(name, words, compact):
    """3 = starts with what was typed, 2 = holds all typed words or the joined text, 1 = holds some, 0 = none."""
    n = _norm(name)
    low = (name or "").lower()
    if compact and n.startswith(compact):
        return 3
    if compact and compact in n:
        return 2
    if words and all(w in low for w in words):
        return 2
    if words and any(w in low for w in words):
        return 1
    return 0


@frappe.whitelist()
def search_item_aliases(txt: str = "", limit: int = 20):
    """Items matching the typed text by their own name or any other name: [{item_code, item_name, stock, name_match, aliases}]."""
    if not (frappe.has_permission("Item", "read") or frappe.has_permission("Item", "select")):
        frappe.throw(frappe._("You can't look at items."), frappe.PermissionError)
    txt = (txt or "").strip()
    words = [w for w in re.split(r"[^0-9a-z\u0080-\uffff]+", txt.lower()) if w]
    compact = _norm(txt)
    if len(compact) < 2:
        return []
    limit = min(int(limit or 20), 40)
    conds, vals = [], {"lim": limit, "compact": f"%{compact}%"}
    if words:
        parts = []
        for i, w in enumerate(words):
            vals[f"w{i}"] = f"%{w}%"
            parts.append(f"(item_name LIKE %(w{i})s OR item_code LIKE %(w{i})s OR IFNULL(custom_aliases, '') LIKE %(w{i})s)")
        conds.append("(" + " AND ".join(parts) + ")")
    conds.append(f"IFNULL({SEARCH}, '') LIKE %(compact)s")
    rows = frappe.db.sql(
        f"""SELECT name, item_code, item_name, custom_aliases FROM `tabItem`
            WHERE disabled = 0 AND ({' OR '.join(conds)}) ORDER BY item_name LIMIT 200""",
        vals, as_dict=True,
    )
    out = []
    for r in rows:
        aliases = [a.strip() for a in re.split(r"[\n;]+", r.custom_aliases or "") if a.strip()]
        name_match = _score(r.item_name, words, compact)
        al = [{"name": a, "match": _score(a, words, compact)} for a in aliases]
        best = max([name_match] + [a["match"] for a in al])
        out.append({"item_code": r.item_code, "item_name": r.item_name, "name_match": name_match, "aliases": al, "_best": best})
    out.sort(key=lambda x: (-x["_best"], x["item_name"]))
    out = out[:limit]
    if out:
        qty = dict(frappe.db.sql(
            "SELECT item_code, SUM(actual_qty) FROM `tabBin` WHERE item_code IN %(c)s GROUP BY item_code",
            {"c": [o["item_code"] for o in out]},
        ))
        for o in out:
            o["stock"] = float(qty.get(o["item_code"]) or 0)
            o.pop("_best", None)
    return out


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


def carry_billed_as(doc, method=None):
    """A line with no "Billed as" gets the item's own name (billed_as_default does the same on validate)."""
    if not frappe.get_meta(f"{doc.doctype} Item").has_field("custom_billed_as"):
        return
    for row in doc.get("items") or []:
        if row.get("item_code") and not row.get("custom_billed_as"):
            row.custom_billed_as = (row.get("item_name") or row.item_code)[:140]


def pos_billed_as_from_map(doc, method=None):
    carry_billed_as(doc, method)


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
