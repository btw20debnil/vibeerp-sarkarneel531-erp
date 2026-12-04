"""Ready-made part: stock query (Viberp): an item's quantity in every warehouse, asked from any voucher. Quantities only,
never cost or value."""
import frappe


@frappe.whitelist()
def find(txt: str = ""):
    """Items matching a name or other name (for the Stock Query box)."""
    from sarkarneel531_erp.vibe_parts.item_alias import search_item_aliases

    return search_item_aliases(txt)


@frappe.whitelist()
def stock(item_code: str):
    if not (frappe.has_permission("Item", "read") or frappe.has_permission("Item", "select")):
        frappe.throw(frappe._("You can't look at items."), frappe.PermissionError)
    rows = frappe.get_all("Bin", filters={"item_code": item_code}, fields=["warehouse", "actual_qty", "reserved_qty"], order_by="warehouse asc")
    return {"uom": frappe.db.get_value("Item", item_code, "stock_uom"), "rows": rows}
