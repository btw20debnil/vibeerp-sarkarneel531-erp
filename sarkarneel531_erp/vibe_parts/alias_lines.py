"""Other names (alias) for the lines in a bill's item box: every enabled item that matches, with no cap on the count.
Read-only."""
import frappe

from sarkarneel531_erp.vibe_parts.item_alias import SEARCH, _norm, _split_aliases


@frappe.whitelist()
def all_matches(txt: str = ""):
    if not (frappe.has_permission("Item", "read") or frappe.has_permission("Item", "select")):
        frappe.throw(frappe._("You can't look at items."), frappe.PermissionError)
    q = _norm(txt)
    if len(q) < 2:
        return []
    items = frappe.get_list("Item", filters={"disabled": 0, SEARCH: ["like", f"%{q}%"]},
                           fields=["item_code", "item_name", "custom_aliases"], limit_page_length=0)
    return [{"item_code": i.item_code, "item_name": i.item_name or i.item_code,
             "aliases": [{"name": a} for a in _split_aliases(i.custom_aliases)]} for i in items]
