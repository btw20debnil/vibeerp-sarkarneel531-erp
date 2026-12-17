"""Stock query (Viberp): an item's quantity in every warehouse, asked from any voucher. Quantities only, never cost or value.
A RG Shop-1 or RG Panel login is shown only their own store's warehouse (stock_scope.py); RG Spare and managers see all.
find() lets the dialog search by name or other name (symbols and capitals ignored)."""
import frappe

from sarkarneel531_erp.vibe_parts.item_search import _matches, _norm
from sarkarneel531_erp.vibe_parts.stock_scope import my_warehouse


def _check():
    if not (frappe.has_permission("Item", "read") or frappe.has_permission("Item", "select")):
        frappe.throw(frappe._("You can't look at items."), frappe.PermissionError)


@frappe.whitelist()
def stock(item_code: str):
    _check()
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
    for code in _matches(q, 30):
        text = frappe.db.get_value("Item", code, "custom_aliases") or ""
        names = [a.strip() for a in text.replace(";", "\n").split("\n") if a.strip()]
        out.append({"item_code": code, "aliases": [{"name": a} for a in names]})
    return out
