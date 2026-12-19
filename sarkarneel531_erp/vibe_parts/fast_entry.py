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
def data(customer: str | None = None, doctype: str = "Sales Invoice"):
    frappe.has_permission(_kind(doctype), "create", throw=True)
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


KINDS = ("Sales Invoice", "Sales Order")


def _kind(doctype):
    if doctype not in KINDS:
        frappe.throw(frappe._("Fast Sale works on a Sales Invoice or a Sales Order."))
    return doctype


def _lines(doc, rows, warehouse):
    from frappe.utils import flt

    has_billed = frappe.get_meta(f"{doc.doctype} Item").has_field("custom_billed_as")
    for r in rows:
        line = {"item_code": r["code"], "qty": flt(r.get("qty")) or 1, "rate": flt(r.get("rate")), "price_list_rate": flt(r.get("rate"))}
        if warehouse:
            line["warehouse"] = warehouse
        if doc.doctype == "Sales Order":
            line["delivery_date"] = doc.delivery_date
        if has_billed and r.get("billed"):
            line["custom_billed_as"] = str(r["billed"])[:140]
        # an invoice made from a Sales Order keeps its link, so the order shows as billed
        if doc.doctype == "Sales Invoice" and r.get("so_detail") and r.get("sales_order"):
            line["sales_order"] = r["sales_order"]
            line["so_detail"] = r["so_detail"]
        doc.append("items", line)


@frappe.whitelist(methods=["POST"])
def save_sale(customer: str, lines: str, name: str | None = None, doctype: str = "Sales Invoice"):
    """The Fast Sale / Fast Order page: save a DRAFT Sales Invoice or Sales Order (a new one, or the draft `name`).

    An ordinary document, so its usual checks run when it is saved. It is not submitted: that is a separate step
    (submit_sale). lines is a JSON list of {code, qty, rate, billed} (+ sales_order, so_detail for an invoice made
    from an order)."""
    import json

    from frappe.utils import today

    from sarkarneel531_erp.vibe_parts.company_stores import store_of, user_company

    doctype = _kind(doctype)
    rows = json.loads(lines) if isinstance(lines, str) else list(lines)
    if not customer:
        frappe.throw(frappe._("Choose the customer first."))
    if not rows:
        frappe.throw(frappe._("Add at least one item."))

    if name:
        doc = frappe.get_doc(doctype, name)
        if doc.docstatus != 0:
            frappe.throw(frappe._("{0} is already submitted, so it cannot be edited here.").format(name))
        doc.check_permission("write")
        company = doc.company
        doc.customer = customer
        doc.set("items", [])
    else:
        frappe.has_permission(doctype, "create", throw=True)
        company = user_company()
        doc = frappe.new_doc(doctype)
        doc.customer = customer
        doc.company = company
        if doctype == "Sales Invoice":
            doc.posting_date = today()
            doc.set_posting_time = 0
            doc.update_stock = 1
        else:
            doc.transaction_date = today()
            doc.delivery_date = today()
    warehouse = store_of(company)
    if warehouse:
        doc.set_warehouse = warehouse
    _lines(doc, rows, warehouse)
    doc.save()
    return {"name": doc.name, "grand_total": doc.grand_total, "docstatus": doc.docstatus, "customer": doc.customer, "doctype": doctype}


@frappe.whitelist(methods=["POST"])
def submit_sale(name: str, doctype: str = "Sales Invoice"):
    """Submit a draft made on the Fast Sale page (the person's own permissions and every usual check apply)."""
    doc = frappe.get_doc(_kind(doctype), name)
    if doc.docstatus != 0:
        frappe.throw(frappe._("{0} is already submitted.").format(name))
    doc.check_permission("submit")
    doc.submit()
    return {"name": doc.name, "grand_total": doc.grand_total, "docstatus": doc.docstatus, "status": doc.status, "customer": doc.customer}


@frappe.whitelist(methods=["GET"])
def drafts():
    """The person's draft Sales Invoices (newest first), for the Fast Sale page."""
    return frappe.get_list("Sales Invoice", filters={"docstatus": 0}, fields=["name", "customer", "grand_total", "modified"],
                           order_by="modified desc", limit_page_length=30)


@frappe.whitelist(methods=["GET"])
def load_draft(name: str, doctype: str = "Sales Invoice"):
    """A draft's customer and lines, to edit it on the Fast Sale page."""
    doc = frappe.get_doc(_kind(doctype), name)
    doc.check_permission("write")
    if doc.docstatus != 0:
        frappe.throw(frappe._("{0} is already submitted, so it cannot be edited here.").format(name))
    return {
        "name": doc.name,
        "customer": doc.customer,
        "lines": [{"code": r.item_code, "item_name": r.item_name, "billed": r.get("custom_billed_as") or "", "qty": r.qty, "rate": r.rate}
                  for r in doc.items],
    }



# ---- Sales Order: the Delivery Date boxes are hidden (an order here is not scheduled for a day) ----
def hide_delivery_date():
    """Hide Delivery Date on the Sales Order and its lines. The date is still filled (today) so ERPNext's own check passes."""
    from frappe.custom.doctype.property_setter.property_setter import make_property_setter

    for doctype, field in (("Sales Order", "delivery_date"), ("Sales Order Item", "delivery_date")):
        make_property_setter(doctype, field, "hidden", "1", "Check")
        make_property_setter(doctype, field, "reqd", "0", "Check")


def fill_delivery_date(doc, method=None):
    """A hidden Delivery Date still needs a value: the order date."""
    date = doc.get("transaction_date") or frappe.utils.today()
    if not doc.get("delivery_date"):
        doc.delivery_date = date
    for row in doc.get("items") or []:
        if not row.get("delivery_date"):
            row.delivery_date = doc.delivery_date
