"""Data for the Fast Entry screen on a Sales Invoice.

One call returns every item the user may sell (the usual store rules apply, because the list comes from frappe.get_list),
with its other names (aliases) and a starting rate: what this customer paid last time,
else the item's selling price. The screen searches this list in the browser, so typing never waits for the server."""

import re

import frappe

LAST_RATE_SOURCES = (
    ("Sales Invoice", "Sales Invoice Item", " and p.is_return = 0"),
    ("Sales Order", "Sales Order Item", ""),
)


@frappe.whitelist(methods=["GET"])
def data(customer: str | None = None):
    frappe.has_permission("Sales Invoice", "create", throw=True)
    fields = ["name", "item_name", "stock_uom"]
    if frappe.get_meta("Item").has_field("custom_aliases"):
        fields.append("custom_aliases")
    items = frappe.get_list("Item", filters={"disabled": 0, "is_sales_item": 1}, fields=fields, limit_page_length=0)
    names = [i.name for i in items]

    prices = {}
    if names:
        for r in frappe.get_all("Item Price", filters={"selling": 1, "item_code": ["in", names]},
                                fields=["item_code", "price_list_rate"], order_by="modified desc"):
            prices.setdefault(r.item_code, r.price_list_rate)

    last = {}
    if customer:
        for parent, child, extra in LAST_RATE_SOURCES:
            rows = frappe.db.sql(
                f"""select c.item_code, c.rate, p.creation from `tab{child}` c join `tab{parent}` p on p.name = c.parent
                    where p.customer = %s and p.docstatus = 1 and c.rate > 0 and c.is_free_item = 0{extra}
                    order by p.creation desc""", customer, as_dict=True)
            for r in rows:
                if r.item_code not in last or r.creation > last[r.item_code][1]:
                    last[r.item_code] = (r.rate, r.creation)

    out = []
    for i in items:
        aliases = [a.strip() for a in re.split(r"[\n;]+", i.get("custom_aliases") or "") if a.strip()]
        rate = last[i.name][0] if i.name in last else prices.get(i.name) or 0
        out.append({"c": i.name, "n": i.item_name or i.name, "a": aliases, "r": rate, "u": i.stock_uom})
    return out
