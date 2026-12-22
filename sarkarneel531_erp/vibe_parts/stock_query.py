"""Stock query (Viberp): an item's quantity in every warehouse, asked from any voucher. Quantities only, never cost or value.
A store login is shown only its own store's warehouse (stock_scope.py); the Administrator and System Managers see all.
find() lets the dialog search by name or other name (symbols and capitals ignored)."""
import frappe

from sarkarneel531_erp.vibe_parts.item_search import _matches, _norm
from sarkarneel531_erp.vibe_parts.stock_scope import my_warehouse
from sarkarneel531_erp.vibe_parts.store_walls import visible_items


def _check():
    if not (frappe.has_permission("Item", "read") or frappe.has_permission("Item", "select")):
        frappe.throw(frappe._("You can't look at items."), frappe.PermissionError)


@frappe.whitelist()
def stock(item_code: str):
    _check()
    frappe.has_permission("Item", "read", doc=item_code, throw=True)
    filters = {"item_code": item_code}
    own = my_warehouse()
    if own:
        filters["warehouse"] = own
    rows = frappe.get_all("Bin", filters=filters, fields=["warehouse", "actual_qty", "reserved_qty"], order_by="warehouse asc")
    return {"uom": frappe.db.get_value("Item", item_code, "stock_uom"), "rows": rows}


@frappe.whitelist()
def find(txt: str):
    """Items whose name or other names contain the typed text: [{item_code, aliases: [{name}]}]."""
    _check()
    q = _norm(txt)
    if len(q) < 2:
        return []
    out = []
    # more than 30 are looked up, as those of other stores are left out
    for code in visible_items(_matches(q, 300))[:30]:
        text = frappe.db.get_value("Item", code, "custom_aliases") or ""
        names = [a.strip() for a in text.replace(";", "\n").split("\n") if a.strip()]
        out.append({"item_code": code, "aliases": [{"name": a} for a in names]})
    return out


@frappe.whitelist(methods=["GET", "POST"])
def stock_many(codes):
    """Stock of several items at once, for the item list in a bill's item box: {item: qty}. A store login sees its own store's
    warehouse only; the Administrator and System Managers see the total over every warehouse. Items the login may not see
    are left out."""
    _check()
    codes = frappe.parse_json(codes) if isinstance(codes, str) else (codes or [])
    codes = visible_items([c for c in codes if isinstance(c, str)][:200])
    if not codes:
        return {}
    own = my_warehouse()
    filters = {"item_code": ["in", codes]}
    if own:
        filters["warehouse"] = own
    out = dict.fromkeys(codes, 0)
    for row in frappe.get_all("Bin", filters=filters, fields=["item_code", "actual_qty"]):
        out[row.item_code] = (out.get(row.item_code) or 0) + (row.actual_qty or 0)
    return out
