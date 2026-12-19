"""Ready-made part: other names (alias) for items (Viberp). On the Item form the aliases are a table, one alias per row
(Item Alias). The hidden text field custom_aliases is kept in step with the table (one per line) for the rest of the
code, and a new item imported with only that text gets its rows made from it. ERPNext's own item dropdown lists the item
by its code and name only; vibe_parts/item_search.py finds it by an alias. Safe to run again."""
import re

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from sarkarneel531_erp.vibe_parts.setters import make_property_setter
from frappe.query_builder import Criterion
from pypika.terms import Case

SEARCH = "custom_alias_search"
TABLE = "custom_alias_rows"
ROW_DT = "Item Alias"
LINES = ["Quotation Item", "Sales Order Item", "Delivery Note Item", "Sales Invoice Item", "POS Invoice Item",
         "Purchase Order Item", "Purchase Receipt Item", "Purchase Invoice Item"]
# everything that is not a letter or a digit: the same rule for what is saved and for what is typed
NORM = re.compile(r"[^0-9A-Za-z\u0080-￿]+")


def _norm(s):
    return NORM.sub("", s or "").lower()


def _words(s):
    return [w for w in NORM.split((s or "").lower()) if w]


def _split_aliases(aliases):
    return [a.strip() for a in re.split(r"[\n;]+", aliases or "") if a.strip()]


def _unique(names):
    out, seen = [], set()
    for n in names:
        n = (n or "").strip()
        if n and n.casefold() not in seen:
            seen.add(n.casefold())
            out.append(n)
    return out


def search_text(aliases, *names):
    """What the search reads: each other name as written, and every name again without spaces and special characters."""
    given = _split_aliases(aliases)
    out, seen = [], set()
    for word in given + [NORM.sub("", t) for t in given + [n for n in names if n]]:
        if word and word.casefold() not in seen:
            seen.add(word.casefold())
            out.append(word)
    return " | ".join(out)


def fill(doc, method=None):
    """Item validate: the alias rows are the source; blank and repeated rows are dropped, and the hidden text and
    search names follow them. A new item that came with only the text (an import) gets its rows from the text."""
    rows = doc.get(TABLE) or []
    if not rows and doc.is_new() and doc.get("custom_aliases"):
        for a in _unique(_split_aliases(doc.custom_aliases)):
            doc.append(TABLE, {"alias_name": a})
        rows = doc.get(TABLE)
    names = _unique([r.alias_name for r in rows])
    if len(names) != len(rows):
        keep, seen = [], set()
        for r in rows:
            n = (r.alias_name or "").strip()
            if n and n.casefold() not in seen:
                seen.add(n.casefold())
                r.alias_name = n
                keep.append(r)
        doc.set(TABLE, keep)
        for i, r in enumerate(doc.get(TABLE), 1):
            r.idx = i
    doc.custom_aliases = "\n".join(names)
    doc.custom_alias_search = search_text(doc.custom_aliases, doc.item_name, doc.item_code)


def setup():
    fields = {"Item": [
        {"fieldname": TABLE, "label": "Other names (alias)", "fieldtype": "Table", "options": ROW_DT, "insert_after": "item_name",
         "description": "One alias per row. Typing any of them in an item box finds this item."},
        {"fieldname": "custom_aliases", "label": "Other names (text)", "fieldtype": "Small Text", "insert_after": TABLE,
         "hidden": 1, "read_only": 1, "no_copy": 0, "print_hide": 1, "description": "Kept in step with the alias rows."},
        {"fieldname": SEARCH, "label": "Search names", "fieldtype": "Small Text", "insert_after": "custom_aliases", "hidden": 1,
         "read_only": 1, "no_copy": 1, "print_hide": 1},
    ]}
    for table in LINES:
        fields[table] = [{"fieldname": "custom_billed_as", "label": "Billed as", "fieldtype": "Autocomplete", "insert_after": "item_code",
                          "in_list_view": 1, "columns": 2}]
    create_custom_fields(fields, update=True)
    frappe.clear_cache(doctype="Item")
    link_search_without_aliases()
    counter_search()
    rows_from_text()
    refresh_search_text()
    frappe.db.commit()
    frappe.clear_cache(doctype="Item")


def rows_from_text():
    """Items that still keep their aliases only as text (one per line) get one alias row per line. Only the alias rows
    are written; items that already have rows are left alone."""
    if not frappe.db.exists("DocType", ROW_DT):
        return
    have_rows = set(frappe.get_all(ROW_DT, filters={"parenttype": "Item", "parentfield": TABLE}, pluck="parent", distinct=True))
    for item in frappe.get_all("Item", filters={"custom_aliases": ["is", "set"]}, fields=["name", "custom_aliases"]):
        if item.name in have_rows:
            continue
        for i, a in enumerate(_unique(_split_aliases(item.custom_aliases)), 1):
            frappe.get_doc({"doctype": ROW_DT, "parent": item.name, "parenttype": "Item", "parentfield": TABLE,
                            "idx": i, "alias_name": a}).db_insert()


def link_search_without_aliases():
    """ERPNext's item dropdown shows every search field under each suggestion: keep the hidden alias text out of it.
    Aliases are found by vibe_parts/item_search.py instead."""
    have = [f.strip() for f in (frappe.get_meta("Item").search_fields or "").split(",") if f.strip()]
    if SEARCH in have:
        make_property_setter("Item", None, "search_fields", ",".join(f for f in have if f != SEARCH), "Data",
                             for_doctype=True, validate_fields_for_doctype=False)


def refresh_search_text():
    """Bring the hidden search text of existing items up to the current rule. Only that hidden field is written."""
    for item in frappe.get_all("Item", fields=["name", "item_name", "item_code", "custom_aliases", SEARCH]):
        text = search_text(item.custom_aliases, item.item_name, item.item_code)
        if text != (item.get(SEARCH) or ""):
            frappe.db.set_value("Item", item.name, SEARCH, text, update_modified=False)


def _user_warehouse():
    wh = frappe.defaults.get_user_default("Warehouse")
    if wh:
        return wh
    profile = frappe.db.get_value("POS Profile User", {"user": frappe.session.user, "parenttype": "POS Profile"}, "parent")
    if profile:
        return frappe.db.get_value("POS Profile", profile, "warehouse")
    return None


def _own_items(item):
    """Only the items of the login's store and of the stores that share items with it."""
    from sarkarneel531_erp.vibe_parts.store_sharing import MARK, mark_values, my_store, visible_stores

    store = my_store()
    if not store:
        return item.disabled == 0
    return item[MARK["Item"]].isin(mark_values("Item", visible_stores("Item", store)) or [""])


def _matching_items(q, words):
    """Up to 20 enabled items that contain the typed text, or every typed word in any order. Exact names come first,
    then names starting with the text, then names containing it, then the any-order matches."""
    item = frappe.qb.DocType("Item")
    text = item[SEARCH]
    fields = (text, item.item_code, item.item_name)
    contains = text.like(f"%{q}%")
    all_words = Criterion.all([Criterion.any([f.like(f"%{w}%") for f in fields]) for w in words])
    exact = Criterion.any([text.like(p) for p in (q, f"{q} | %", f"% | {q}", f"% | {q} | %")])
    starts = Criterion.any([text.like(f"{q}%"), text.like(f"% | {q}%")])
    rank = Case().when(exact, 0).when(starts, 1).when(contains, 2).else_(3)
    return (
        frappe.qb.from_(item)
        .select(item.name, item.item_code, item.item_name, item.custom_aliases)
        .where(item.disabled == 0)
        .where(contains | all_words)
        .where(_own_items(item))
        .orderby(rank)
        .orderby(item.item_name)
        .limit(20)
    ).run(as_dict=True)


def _score(name, q, words):
    """How well one name fits what was typed: 3 exact, 2 contains it, 1 has every word, 0 not."""
    n = _norm(name)
    if n == q:
        return 3
    if q in n:
        return 2
    return 1 if all(w in n for w in words) else 0


@frappe.whitelist()
def search_item_aliases(txt: str = "", warehouse: str | None = None):
    """Read-only: up to 20 items whose name, code or other names match the text typed (spaces and special characters
    ignored, words in any order). Matching names are flagged, best first. Stock is in the user's store warehouse."""
    if not (frappe.has_permission("Item", "read") or frappe.has_permission("Item", "select")):
        frappe.throw(frappe._("You can't look at items."), frappe.PermissionError)
    words = _words(txt)[:10]
    q = "".join(words)
    if len(q) < 2:
        return []
    rows = _matching_items(q, words)
    wh = warehouse or _user_warehouse()
    stock = {}
    if rows and wh:
        for b in frappe.get_all("Bin", filters={"warehouse": wh, "item_code": ["in", [r.item_code for r in rows]]},
                                fields=["item_code", "actual_qty"]):
            stock[b.item_code] = b.actual_qty
    out = []
    for r in rows:
        aliases = [{"name": a, "match": _score(a, q, words)} for a in _split_aliases(r.custom_aliases)]
        aliases.sort(key=lambda a: -a["match"])
        out.append({
            "item_code": r.item_code, "item_name": r.item_name or r.item_code,
            "name_match": max(_score(r.item_name, q, words), _score(r.item_code, q, words)),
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


def dedupe_rows(parent=None):
    """Drop repeated alias rows (same alias, any capitals, on the same item), keeping the first, and number the rest again.
    Safe to run again. Returns how many rows were removed."""
    filters = {"parenttype": "Item", "parentfield": TABLE}
    if parent:
        filters["parent"] = parent
    seen, drop, touched = set(), [], set()
    for r in frappe.get_all(ROW_DT, filters=filters, fields=["name", "parent", "alias_name"], order_by="parent asc, idx asc, creation asc"):
        key = (r.parent, (r.alias_name or "").strip().casefold())
        if not key[1] or key in seen:
            drop.append(r.name)
            touched.add(r.parent)
        seen.add(key)
    for i in range(0, len(drop), 500):
        frappe.db.delete(ROW_DT, {"name": ["in", drop[i : i + 500]]})
    for p in touched:
        for n, name in enumerate(frappe.get_all(ROW_DT, filters={"parent": p, "parentfield": TABLE}, order_by="idx asc, creation asc",
                                                pluck="name"), 1):
            frappe.db.set_value(ROW_DT, name, "idx", n, update_modified=False)
    return len(drop)


def dedupe_new_item(doc, method=None):
    """After an item is created (also by Data Import): no repeated alias rows."""
    dedupe_rows(doc.name)
