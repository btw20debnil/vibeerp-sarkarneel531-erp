"""Data and saving for the Fast Sale / Fast Order / Fast Purchase / Fast Purchase Order pages.

One call returns every item the user may sell (or buy), with its other names (aliases) and a starting rate: what this
customer (or supplier) was charged (or charged us) last time, else the item's selling (or buying) price. The page searches
this list in the browser, so typing never waits for the server. Saving makes an ordinary draft document, so every check
and hook of the normal form runs (store rules, credit limit, stock, accounts). Submitting is done on the form."""

import re

import frappe

# per document: the party field, the side of the business, the table of lines, the link a line keeps to its order
KINDS = {
    "Sales Invoice": {"party": "customer", "side": "sell", "order": ("sales_order", "so_detail")},
    "Sales Order": {"party": "customer", "side": "sell"},
    "Purchase Invoice": {"party": "supplier", "side": "buy", "order": ("purchase_order", "po_detail")},
    "Purchase Order": {"party": "supplier", "side": "buy"},
}

LAST_RATE_SOURCES = {
    "sell": (("Sales Invoice", "Sales Invoice Item", " and p.is_return = 0"), ("Sales Order", "Sales Order Item", "")),
    "buy": (("Purchase Invoice", "Purchase Invoice Item", " and p.is_return = 0"), ("Purchase Order", "Purchase Order Item", "")),
}


def _kind(doctype):
    if doctype not in KINDS:
        frappe.throw(frappe._("Fast Entry works on a Sales or Purchase Invoice or Order."))
    return doctype


@frappe.whitelist(methods=["GET"])
def data(party: str | None = None, doctype: str = "Sales Invoice", customer: str | None = None):
    party = party or customer
    kind = KINDS[_kind(doctype)]
    frappe.has_permission(doctype, "create", throw=True)
    sell = kind["side"] == "sell"
    fields = ["name", "item_name", "stock_uom"]
    if frappe.get_meta("Item").has_field("custom_aliases"):
        fields.append("custom_aliases")
    items = frappe.get_list("Item", filters={"disabled": 0, "is_sales_item" if sell else "is_purchase_item": 1}, fields=fields,
                            limit_page_length=0)
    names = [i.name for i in items]

    prices = {}
    if names:
        for r in frappe.get_all("Item Price", filters={"selling" if sell else "buying": 1, "item_code": ["in", names]},
                                fields=["item_code", "price_list_rate"], order_by="modified desc"):
            prices.setdefault(r.item_code, r.price_list_rate)

    last = {}
    if party:
        for parent, child, extra in LAST_RATE_SOURCES[kind["side"]]:
            rows = frappe.db.sql(
                f"""select c.item_code, c.rate, p.creation from `tab{child}` c join `tab{parent}` p on p.name = c.parent
                    where p.{kind["party"]} = %s and p.docstatus = 1 and c.rate > 0 and c.is_free_item = 0{extra}
                    order by p.creation desc""", party, as_dict=True)
            for r in rows:
                if r.item_code not in last or r.creation > last[r.item_code][1]:
                    last[r.item_code] = (r.rate, r.creation)

    out = []
    for i in items:
        aliases = [a.strip() for a in re.split(r"[\n;]+", i.get("custom_aliases") or "") if a.strip()]
        rate = last[i.name][0] if i.name in last else prices.get(i.name) or 0
        out.append({"c": i.name, "n": i.item_name or i.name, "a": aliases, "r": rate, "u": i.stock_uom})
    return out


def _lines(doc, rows, warehouse):
    from frappe.utils import flt

    kind = KINDS[doc.doctype]
    has_billed = frappe.get_meta(f"{doc.doctype} Item").has_field("custom_billed_as")
    for r in rows:
        line = {"item_code": r["code"], "qty": flt(r.get("qty")) or 1, "rate": flt(r.get("rate")), "price_list_rate": flt(r.get("rate"))}
        if warehouse:
            line["warehouse"] = warehouse
        if doc.doctype == "Sales Order":
            line["delivery_date"] = doc.delivery_date
        if doc.doctype == "Purchase Order":
            line["schedule_date"] = doc.schedule_date
        if has_billed and r.get("billed"):
            line["custom_billed_as"] = str(r["billed"])[:140]
        # an invoice made from an order keeps its link, so the order shows as billed
        if kind.get("order") and r.get("order") and r.get("order_detail"):
            line[kind["order"][0]] = r["order"]
            line[kind["order"][1]] = r["order_detail"]
        doc.append("items", line)


@frappe.whitelist(methods=["POST"])
def save_sale(lines: str, party: str | None = None, name: str | None = None, doctype: str = "Sales Invoice",
              customer: str | None = None):
    """Save a DRAFT Sales Invoice, Sales Order, Purchase Invoice or Purchase Order (a new one, or the draft `name`).

    An ordinary document, so its usual checks run when it is saved. It is not submitted: that is done on the form.
    lines is a JSON list of {code, qty, rate, billed} (+ order, order_detail for an invoice made from an order)."""
    import json

    from frappe.utils import today

    from sarkarneel531_erp.vibe_parts.company_stores import store_of, user_company

    party = party or customer
    doctype = _kind(doctype)
    field = KINDS[doctype]["party"]
    rows = json.loads(lines) if isinstance(lines, str) else list(lines)
    if not party:
        frappe.throw(frappe._("Choose the {0} first.").format(frappe._(field.title())))
    if not rows:
        frappe.throw(frappe._("Add at least one item."))

    if name:
        doc = frappe.get_doc(doctype, name)
        if doc.docstatus != 0:
            frappe.throw(frappe._("{0} is already submitted, so it cannot be edited here.").format(name))
        doc.check_permission("write")
        company = doc.company
        doc.set(field, party)
        doc.set("items", [])
    else:
        frappe.has_permission(doctype, "create", throw=True)
        company = user_company()
        doc = frappe.new_doc(doctype)
        doc.set(field, party)
        doc.company = company
        if doctype in ("Sales Invoice", "Purchase Invoice"):
            doc.posting_date = today()
            doc.set_posting_time = 0
            doc.update_stock = 1
        elif doctype == "Sales Order":
            doc.transaction_date = today()
            doc.delivery_date = today()
        else:
            doc.transaction_date = today()
            doc.schedule_date = today()
    warehouse = store_of(company)
    if warehouse:
        doc.set_warehouse = warehouse
    _lines(doc, rows, warehouse)
    doc.save()
    # ERPNext's "Expense Head changed" note is only information; the Fast page does not need a pop-up for it
    frappe.local.message_log = [m for m in frappe.local.message_log if "Expense Head Changed" not in str(m)]
    return {"name": doc.name, "grand_total": doc.grand_total, "docstatus": doc.docstatus, "party": doc.get(field), "doctype": doctype}


@frappe.whitelist(methods=["POST"])
def submit_sale(name: str, doctype: str = "Sales Invoice"):
    """Submit a draft (the person's own permissions and every usual check apply)."""
    doc = frappe.get_doc(_kind(doctype), name)
    if doc.docstatus != 0:
        frappe.throw(frappe._("{0} is already submitted.").format(name))
    doc.check_permission("submit")
    doc.submit()
    return {"name": doc.name, "grand_total": doc.grand_total, "docstatus": doc.docstatus, "status": doc.status,
            "party": doc.get(KINDS[doctype]["party"])}


@frappe.whitelist(methods=["GET"])
def load_draft(name: str, doctype: str = "Sales Invoice"):
    """A draft's party and lines, to edit it on the Fast Entry page."""
    doc = frappe.get_doc(_kind(doctype), name)
    doc.check_permission("write")
    if doc.docstatus != 0:
        frappe.throw(frappe._("{0} is already submitted, so it cannot be edited here.").format(name))
    return {
        "name": doc.name,
        "party": doc.get(KINDS[doctype]["party"]),
        "lines": [{"code": r.item_code, "item_name": r.item_name, "billed": r.get("custom_billed_as") or "", "qty": r.qty, "rate": r.rate}
                  for r in doc.items],
    }


# ---- Sales Order / Purchase Order: the Delivery Date / Required By boxes are hidden (an order here is not scheduled for a day) ----
def hide_delivery_date():
    """Hide Delivery Date (Sales Order) and Required By (Purchase Order), on the order and its lines. The date is still
    filled (the order date) so ERPNext's own check passes."""
    from frappe.custom.doctype.property_setter.property_setter import make_property_setter

    for doctype, field in (("Sales Order", "delivery_date"), ("Sales Order Item", "delivery_date"),
                           ("Purchase Order", "schedule_date"), ("Purchase Order Item", "schedule_date")):
        make_property_setter(doctype, field, "hidden", "1", "Check")
        make_property_setter(doctype, field, "reqd", "0", "Check")


def fill_delivery_date(doc, method=None):
    """A hidden Delivery Date / Required By still needs a value: the order date."""
    field = "delivery_date" if doc.doctype == "Sales Order" else "schedule_date"
    date = doc.get("transaction_date") or frappe.utils.today()
    if not doc.get(field):
        doc.set(field, date)
    for row in doc.get("items") or []:
        if not row.get(field):
            row.set(field, doc.get(field))


@frappe.whitelist(methods=["GET"])
def app_version():
    """A number that changes whenever this app's scripts or code change. The browser asks for it now and then and reloads
    itself when it differs, so a screen never keeps running old code."""
    import os
    import time

    cached = getattr(frappe.local, "_vibe_ver", None) or _VER_CACHE
    if cached and time.time() - cached[0] < 3:
        return cached[1]
    root = os.path.dirname(os.path.dirname(__file__))
    newest = 0
    for folder, _dirs, files in os.walk(root):
        if "__pycache__" in folder or "node_modules" in folder:
            continue
        for f in files:
            if f.endswith((".js", ".py", ".css", ".json")):
                try:
                    newest = max(newest, int(os.path.getmtime(os.path.join(folder, f))))
                except OSError:
                    pass
    _VER_CACHE[:] = [time.time(), str(newest)]
    return str(newest)


_VER_CACHE = []
