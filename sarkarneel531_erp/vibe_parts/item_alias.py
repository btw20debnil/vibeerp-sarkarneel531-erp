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


NORM = re.compile(r"[^0-9A-Za-z\u0080-\uffff]+")


def _norm(s):
    return NORM.sub("", s or "").lower()


def _user_warehouse():
    wh = frappe.defaults.get_user_default("Warehouse")
    if wh:
        return wh
    profile = frappe.db.get_value("POS Profile User", {"user": frappe.session.user, "parenttype": "POS Profile"}, "parent")
    if profile:
        return frappe.db.get_value("POS Profile", profile, "warehouse")
    return None


@frappe.whitelist()
def search_item_aliases(txt: str = "", warehouse: str | None = None):
    """Read-only: up to 20 items whose name, code or one of their other names matches the text typed (spaces and
    special characters ignored). Matching names come first, flagged. Stock is in the user's store warehouse."""
    if not (frappe.has_permission("Item", "read") or frappe.has_permission("Item", "select")):
        frappe.throw(frappe._("You can't look at items."), frappe.PermissionError)
    txt = (txt or "").strip()
    q = _norm(txt)
    if len(q) < 2:
        return []
    raw = txt.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    rows = frappe.db.sql(
        """select name, item_code, item_name, custom_aliases from `tabItem`
        where disabled = 0 and (custom_alias_search like %(q)s or item_code like %(raw)s or item_name like %(raw)s)
        order by (item_code like %(pre)s or item_name like %(pre)s) desc, item_name asc limit 20""",
        {"q": f"%{q}%", "raw": f"%{raw}%", "pre": f"{raw}%"},
        as_dict=True,
    )
    wh = warehouse or _user_warehouse()
    stock = {}
    if rows and wh:
        for b in frappe.get_all("Bin", filters={"warehouse": wh, "item_code": ["in", [r.item_code for r in rows]]},
                                fields=["item_code", "actual_qty"]):
            stock[b.item_code] = b.actual_qty
    out = []
    for r in rows:
        names = [a.strip() for a in re.split(r"[\n;]+", r.custom_aliases or "") if a.strip()]
        aliases = [{"name": a, "match": 1 if q in _norm(a) else 0} for a in names]
        aliases.sort(key=lambda a: -a["match"])
        out.append({
            "item_code": r.item_code, "item_name": r.item_name or r.item_code,
            "name_match": 1 if (q in _norm(r.item_name) or q in _norm(r.item_code)) else 0,
            "aliases": aliases, "stock": stock.get(r.item_code, 0) if wh else None, "warehouse": wh,
        })
    return out


def carry_billed_as(doc, method=None):
    """A Sales Invoice made from POS Invoices keeps the 'Billed as' name of each line."""
    meta = frappe.get_meta("Sales Invoice Item")
    if not (meta.has_field("custom_billed_as") and meta.has_field("pos_invoice_item")):
        return
    if not frappe.get_meta("POS Invoice Item").has_field("custom_billed_as"):
        return
    from frappe.utils import flt

    if not any(r.get("pos_invoice_item") for r in doc.get("items") or []):
        return
    batch_cache = {}

    def batch_items(pos_invoice):
        """All POS Invoice lines of the merge log that holds this POS Invoice."""
        if pos_invoice not in batch_cache:
            logs = frappe.get_all("POS Invoice Reference", filters={"pos_invoice": pos_invoice, "parenttype": "POS Invoice Merge Log"},
                                  pluck="parent")
            invoices = frappe.get_all("POS Invoice Reference", filters={"parent": ["in", logs], "parenttype": "POS Invoice Merge Log"},
                                      pluck="pos_invoice") if logs else [pos_invoice]
            lines = frappe.get_all("POS Invoice Item", filters={"parent": ["in", invoices]},
                                   fields=["name", "parent", "idx", "item_code", "uom", "rate", "warehouse", "qty", "custom_billed_as"],
                                   order_by="parent asc, idx asc")
            batch_cache[pos_invoice] = lines
            for ln in lines:
                batch_cache[ln.parent] = lines
        return batch_cache[pos_invoice]

    new_rows = []
    for row in list(doc.get("items") or []):
        if not row.get("pos_invoice_item"):
            continue
        src = frappe.db.get_value("POS Invoice Item", row.pos_invoice_item, ["parent", "custom_billed_as"], as_dict=True)
        if not src:
            continue
        groups = {}
        for ln in batch_items(src.parent):
            if (ln.item_code == row.item_code and ln.uom == row.uom and flt(ln.rate) == flt(row.rate)
                    and (not row.get("warehouse") or not ln.warehouse or ln.warehouse == row.warehouse)):
                g = groups.setdefault(ln.custom_billed_as or "", {"qty": 0, "first": ln.name})
                g["qty"] += flt(ln.qty)
        if len(groups) > 1 and abs(sum(g["qty"] for g in groups.values()) - flt(row.qty)) < 0.0001:
            # the standard merge added lines of different 'Billed as' together: split them again, one line per name
            own = src.custom_billed_as or ""
            keys = [own] + [k for k in groups if k != own] if own in groups else list(groups)
            base = row.as_dict()
            for k in keys[1:]:
                new = {f: v for f, v in base.items() if f not in ("name", "idx", "creation", "modified", "owner", "modified_by")}
                new.update({"qty": groups[k]["qty"], "custom_billed_as": k or None, "pos_invoice_item": groups[k]["first"],
                            "stock_qty": groups[k]["qty"] * flt(row.get("conversion_factor") or 1)})
                new_rows.append((row, new))
            first = groups[keys[0]]
            row.qty = first["qty"]
            row.stock_qty = first["qty"] * flt(row.get("conversion_factor") or 1)
            row.custom_billed_as = keys[0] or None
        elif not row.get("custom_billed_as"):
            name = (next(iter(groups)) if len(groups) == 1 else None) or src.custom_billed_as
            if name:
                row.custom_billed_as = name
    for after, new in new_rows:
        doc.append("items", new)
    if new_rows:
        for i, r in enumerate(doc.items, 1):
            r.idx = i


def pos_billed_as_from_map(doc, method=None):
    """POS Invoice: fill an empty 'Billed as' on each line from the hidden transport field custom_billed_map
    (JSON list of {item_code, idx, name} written by the counter screen)."""
    import json

    if not (doc.meta.has_field("custom_billed_map") and frappe.get_meta(f"{doc.doctype} Item").has_field("custom_billed_as")):
        return
    raw = doc.get("custom_billed_map")
    if not raw:
        return
    try:
        data = json.loads(raw)
    except ValueError:
        return
    if not isinstance(data, list):
        return
    by_idx = {(d.get("item_code"), int(d.get("idx") or 0)): d.get("name") for d in data if isinstance(d, dict)}
    by_code = {}
    for d in data:
        if isinstance(d, dict) and d.get("item_code") and d.get("name"):
            by_code[d["item_code"]] = d["name"]
    for row in doc.get("items") or []:
        if row.get("custom_billed_as"):
            continue
        name = by_idx.get((row.item_code, row.idx)) or by_code.get(row.item_code)
        if name:
            row.custom_billed_as = str(name)[:140]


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
