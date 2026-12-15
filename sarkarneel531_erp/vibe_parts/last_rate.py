"""The rate a customer paid last time for an item.

The Sales Order and Sales Invoice screens ask for it when an item is picked and fill it in as the rate. It is the rate
on the customer's most recent submitted Sales Invoice or Sales Order line for that item (returns and free items left
out), from any store, in the same unit when the line has one. If the customer never bought the item, nothing comes
back and the normal selling price stays."""

import frappe

SOURCES = (
    ("Sales Invoice", "Sales Invoice Item", " and p.is_return = 0"),
    ("Sales Order", "Sales Order Item", ""),
)


@frappe.whitelist(methods=["GET"])
def last_rate(customer: str, item_code: str, uom: str | None = None):
    frappe.has_permission("Sales Invoice", "create", throw=True)
    if not customer or not item_code:
        return None
    found = []
    for parent, child, extra in SOURCES:
        unit = " and c.uom = %(uom)s" if uom else ""
        found += frappe.db.sql(
            f"""select c.rate as rate, p.creation as creation
                from `tab{child}` c join `tab{parent}` p on p.name = c.parent
                where p.customer = %(customer)s and p.docstatus = 1 and c.item_code = %(item)s
                  and c.rate > 0 and c.is_free_item = 0{extra}{unit}
                order by p.creation desc limit 1""",
            {"customer": customer, "item": item_code, "uom": uom},
            as_dict=True,
        )
    if not found:
        return None
    return max(found, key=lambda r: r.creation).rate
