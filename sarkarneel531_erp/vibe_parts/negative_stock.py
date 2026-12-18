"""Selling stock that is not in the store yet (Stock Settings > Allow Negative Stock is on).

ERPNext still wants a cost for an item to post a sale. An item that has never been bought has none, so the sale stopped
with "Valuation Rate for the Item ... is required". Here such a line is marked "Allow Zero Valuation Rate", so the sale goes
through at nil cost. When the item is bought later, ERPNext's own repost of the negative stock fills in the cost.
Items that already have a cost anywhere (the store's stock, the item, its last purchase) are left to ERPNext. Viberp."""
import frappe
from frappe.utils import flt


def apply(doc, method=None):
    if not flt(frappe.db.get_single_value("Stock Settings", "allow_negative_stock")):
        return
    for row in doc.get("items") or []:
        code = row.get("item_code")
        if not code or row.get("allow_zero_valuation_rate") or not frappe.get_cached_value("Item", code, "is_stock_item"):
            continue
        in_store = frappe.db.get_value("Bin", {"item_code": code, "warehouse": row.get("warehouse")}, "valuation_rate")
        item = frappe.db.get_value("Item", code, ["valuation_rate", "last_purchase_rate"], as_dict=True) or {}
        if not (flt(in_store) or flt(item.get("valuation_rate")) or flt(item.get("last_purchase_rate"))):
            row.allow_zero_valuation_rate = 1
