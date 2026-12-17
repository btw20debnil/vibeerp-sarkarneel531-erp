"""RG Shop-1 buys from RG Spare (goods in transit), as in the Procure to Pay sheet.

Only RG Shop-1 gets stock this way, and RG Shop-1 gets its stock only from RG Spare (RECEIVER / SENDER below).
RG Spare makes an ordinary sales invoice to a customer named like the receiving store ("RG Shop-1"); the goods leave
RG Spare at once. They are "In transit" until RG Shop-1 accepts the invoice: accepting makes and submits the purchase invoice
from the supplier named like the sending store ("RG Spare") into the receiving store, so the stock arrives there and
RG Shop-1 owes RG Spare, and the sales invoice shows "Received". No purchase order, no stock transfer entry.
The sales invoice carries custom_accepted_pi (the purchase invoice, plain text so it can still be cancelled) and
custom_transfer_status (In transit / Received). If the purchase invoice is cancelled the sales invoice is In transit again
and waits again. A purchase invoice or order into RG Shop-1 from any other supplier is refused. ERPNext does all the posting."""

import json

import frappe
from frappe import _
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.utils import flt, today

from sarkarneel531_erp.vibe_parts.credit_sale_store import _stores, user_store

RECEIVER = "RG Shop-1 - RGS"
SENDER = "RG Spare"

CUSTOM_FIELD = {
    "Sales Invoice": [
        {
            "fieldname": "custom_accepted_pi",
            "label": "Accepted by (store purchase invoice)",
            "fieldtype": "Data",
            "read_only": 1,
            "no_copy": 1,
            "print_hide": 1,
            "insert_after": "customer",
        },
        {
            "fieldname": "custom_transfer_status",
            "label": "Store transfer",
            "fieldtype": "Select",
            "options": "\nIn transit\nReceived",
            "read_only": 1,
            "no_copy": 1,
            "print_hide": 1,
            "in_list_view": 0,
            "in_standard_filter": 1,
            "insert_after": "custom_accepted_pi",
        },
    ]
}


def setup():
    # the first version of the mark was a link, which stopped the purchase invoice being cancelled
    old = frappe.db.get_value("Custom Field", {"dt": "Sales Invoice", "fieldname": "custom_accepted_by"})
    if old:
        frappe.delete_doc("Custom Field", old, force=True)
    create_custom_fields(CUSTOM_FIELD, update=True)
    # invoices made before the status existed
    for r in frappe.get_all("Sales Invoice", filters={"docstatus": 1, "is_return": 0, "custom_transfer_status": ["in", ["", None]]},
                            fields=["name", "customer", "company", "set_warehouse", "custom_accepted_pi"]):
        if _is_store_sale(r):
            _status(r.name, r.custom_accepted_pi)


def _company():
    from sarkarneel531_erp.vibe_parts.company_stores import user_company

    return user_company()


def _short(warehouse):
    return (warehouse or "").split(" - ")[0]


def _check_store(store, company):
    if store != RECEIVER:
        frappe.throw(_("Only {0} accepts invoices from {1}.").format(_short(RECEIVER), SENDER))
    mine = user_store(company)
    if mine and mine != store:
        frappe.throw(_("You accept invoices for your own store only ({0}).").format(mine))


def only_from_sender(doc, method=None):
    """Purchase Invoice / Purchase Order before_validate: stock into RG Shop-1 comes only from RG Spare."""
    if doc.get("is_return") or doc.get("supplier") == SENDER:
        return
    warehouses = {r.get("warehouse") for r in doc.get("items") or []} | {doc.get("set_warehouse")}
    if RECEIVER in warehouses:
        frappe.throw(
            _("{0} gets its stock only from {1}. Choose supplier {1}, or use Accept from Store.").format(_short(RECEIVER), SENDER),
            title=_("Not allowed"),
        )


def _seller_warehouse(si):
    if si.get("set_warehouse"):
        return si.set_warehouse
    return frappe.db.get_value("Sales Invoice Item", {"parent": si.name}, "warehouse")


def _is_store_sale(si):
    """A sale from one store to another store (the customer is named like a store, and it is not the seller itself)."""
    stores = {_short(s) for s in _stores(si.get("company") or _company())}
    seller = _short(_seller_warehouse(si))
    return si.get("customer") in stores and seller in stores and seller != si.get("customer")


def _status(name, accepted_pi):
    received = bool(accepted_pi) and frappe.db.get_value("Purchase Invoice", accepted_pi, "docstatus") == 1
    frappe.db.set_value("Sales Invoice", name, "custom_transfer_status", "Received" if received else "In transit", update_modified=False)


def mark_sent(doc, method=None):
    """Sales Invoice on_submit: a sale to another store starts In transit."""
    if not doc.get("is_return") and _is_store_sale(doc):
        _status(doc.name, None)


def mark_back(doc, method=None):
    """Purchase Invoice on_cancel: the sales invoice it accepted is In transit again."""
    for name in frappe.get_all("Sales Invoice", filters={"custom_accepted_pi": doc.name}, pluck="name"):
        frappe.db.set_value("Sales Invoice", name, "custom_transfer_status", "In transit", update_modified=False)


def _waiting(store, company):
    """RG Spare's sales invoices to this store that have not been accepted (still in transit)."""
    rows = frappe.get_all(
        "Sales Invoice",
        filters={"customer": _short(store), "company": company, "docstatus": 1, "is_return": 0},
        fields=["name", "customer", "company", "posting_date", "grand_total", "total_qty", "set_warehouse", "custom_accepted_pi"],
        order_by="posting_date asc, creation asc",
    )
    out = []
    for r in rows:
        if r.custom_accepted_pi and frappe.db.get_value("Purchase Invoice", r.custom_accepted_pi, "docstatus") == 1:
            continue
        r["seller"] = _short(_seller_warehouse(r))
        if r["seller"] != SENDER:
            continue
        out.append(r)
    return out


@frappe.whitelist(methods=["GET"])
def pending(store: str):
    """Sales invoices RG Spare made to this store and not yet accepted (the goods in transit)."""
    frappe.has_permission("Purchase Invoice", "create", throw=True)
    company = _company()
    _check_store(store, company)
    return [
        {"name": r.name, "posting_date": str(r.posting_date), "seller": r.seller, "qty": r.total_qty, "total": r.grand_total}
        for r in _waiting(store, company)
    ]


@frappe.whitelist(methods=["GET"])
def can_accept(company: str | None = None):
    """True when the person may use Accept from Store: the owner (no store of their own) or RG Shop-1's user."""
    mine = user_store(company or _company())
    return {"allowed": (not mine) or mine == RECEIVER, "store": RECEIVER}


@frappe.whitelist(methods=["POST"])
def accept(store: str, names: str):
    """Accept the chosen sales invoices: make and submit one purchase invoice for each, into this store."""
    frappe.has_permission("Purchase Invoice", "create", throw=True)
    company = _company()
    _check_store(store, company)
    chosen = json.loads(names) if isinstance(names, str) else list(names)
    waiting = {r.name: r for r in _waiting(store, company)}
    made = []
    for name in chosen:
        if name not in waiting:
            frappe.throw(_("{0} is not waiting for {1} (already accepted, or not made to it).").format(name, store))
        seller = waiting[name].seller
        if not frappe.db.exists("Supplier", seller):
            frappe.throw(_("Make a supplier named {0} first, so {1} can be accepted.").format(seller, name))
        si = frappe.get_doc("Sales Invoice", name)
        pi = frappe.new_doc("Purchase Invoice")
        pi.company = company
        pi.supplier = seller
        pi.posting_date = today()
        pi.set_posting_time = 1
        pi.bill_no = si.name
        pi.bill_date = si.posting_date
        pi.update_stock = 1
        pi.set_warehouse = store
        for row in si.items:
            pi.append("items", {
                "item_code": row.item_code,
                "qty": flt(row.qty),
                "uom": row.uom,
                "rate": flt(row.rate),
                "warehouse": store,
                "custom_billed_as": row.get("custom_billed_as"),
            })
        pi.insert()
        pi.submit()
        frappe.db.set_value("Sales Invoice", name, "custom_accepted_pi", pi.name, update_modified=False)
        _status(name, pi.name)
        made.append({"sales_invoice": name, "purchase_invoice": pi.name})
    return made
