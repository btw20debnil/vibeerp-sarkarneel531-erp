"""Store-wise profit: every sales and purchase document that posts to the books gets, on each line, the cost
centre of the store warehouse on that line (a cost centre with the same name as the warehouse, e.g. RG Shop-1 - RGS).
The document's own cost centre follows its first store line. A warehouse with no cost centre of its own
(Stores, Finished Goods, Goods In Transit, Work In Progress) is left alone: those lines stay on whatever
cost centre the document already had (the company default, Main). Posted entries are not rewritten."""

import frappe


def _store_cost_centres(company):
    return set(frappe.get_all("Cost Center", filters={"company": company, "is_group": 0}, pluck="name"))


def set_store_cost_centre(doc, method=None):
    company = doc.get("company")
    items = doc.get("items") or []
    if not company or not items:
        return
    centres = _store_cost_centres(company)
    header_warehouse = doc.get("set_warehouse")
    first = None
    for row in items:
        warehouse = row.get("warehouse") or header_warehouse
        if warehouse and warehouse in centres:
            row.cost_center = warehouse
            first = first or warehouse
    if first and doc.meta.has_field("cost_center"):
        doc.cost_center = first
