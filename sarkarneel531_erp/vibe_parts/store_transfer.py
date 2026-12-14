"""Store B buys from Store A (goods in transit), as in the Procure to Pay sheet.

Store A makes an ordinary sales invoice to a customer named like the receiving store ("Store B"); the goods leave
Store A at once. They are "in transit" until Store B accepts the invoice: accepting makes and submits the purchase invoice
from the supplier named like the sending store ("Store A") into the receiving store, so the stock arrives there and
Store B owes Store A. No purchase order, no stock transfer entry. An accepted sales invoice is marked (custom_accepted_pi,
plain text so the purchase invoice can still be cancelled) and leaves the waiting list; if its purchase invoice is
cancelled it waits again. ERPNext does all the posting."""

import json

import frappe
from frappe import _
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.utils import flt, today

from sarkarneel531_erp.vibe_parts.credit_sale_store import _stores, user_store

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
        }
    ]
}


def setup():
    # the first version of the mark was a link, which stopped the purchase invoice being cancelled
    old = frappe.db.get_value("Custom Field", {"dt": "Sales Invoice", "fieldname": "custom_accepted_by"})
    if old:
        frappe.delete_doc("Custom Field", old, force=True)
    create_custom_fields(CUSTOM_FIELD, update=True)


def _company():
    return frappe.defaults.get_user_default("Company") or frappe.db.get_single_value("Global Defaults", "default_company")


def _short(warehouse):
    return (warehouse or "").split(" - ")[0]


def _check_store(store, company):
    if store not in _stores(company):
        frappe.throw(_("{0} is not a store.").format(store))
    mine = user_store(company)
    if mine and mine != store:
        frappe.throw(_("You accept invoices for your own store only ({0}).").format(mine))


def _seller_warehouse(si):
    if si.get("set_warehouse"):
        return si.set_warehouse
    return frappe.db.get_value("Sales Invoice Item", {"parent": si.name}, "warehouse")


def _waiting(store, company):
    rows = frappe.get_all(
        "Sales Invoice",
        filters={"customer": _short(store), "company": company, "docstatus": 1, "is_return": 0},
        fields=["name", "posting_date", "grand_total", "total_qty", "set_warehouse", "custom_accepted_pi"],
        order_by="posting_date asc, creation asc",
    )
    out = []
    for r in rows:
        if r.custom_accepted_pi and frappe.db.get_value("Purchase Invoice", r.custom_accepted_pi, "docstatus") == 1:
            continue
        r["seller"] = _short(_seller_warehouse(r))
        out.append(r)
    return out


@frappe.whitelist(methods=["GET"])
def pending(store: str):
    """Sales invoices made to this store by another store and not yet accepted (the goods in transit)."""
    frappe.has_permission("Purchase Invoice", "create", throw=True)
    company = _company()
    _check_store(store, company)
    return [
        {"name": r.name, "posting_date": str(r.posting_date), "seller": r.seller, "qty": r.total_qty, "total": r.grand_total}
        for r in _waiting(store, company)
    ]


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
        made.append({"sales_invoice": name, "purchase_invoice": pi.name})
    return made
