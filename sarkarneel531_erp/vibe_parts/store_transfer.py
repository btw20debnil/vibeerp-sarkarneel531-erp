"""A store that buys from the head store (RG Shop-1 from RG Spare) takes goods in transit, as in the Procure to Pay sheet.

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

from sarkarneel531_erp.vibe_parts.company_stores import NAME_FIELD, ROLE_FIELD, head_company, store_name, store_of

# No store name is written here. The sender is the head company (role Head); the receivers are the companies that have a
# store name and no role (like RG Shop-1): Head sells to them, they accept, each in its own books.


def sender():
    """The sending store's name: the head company's store name (RG Spare)."""
    head = head_company()
    return store_name(head) if head else ""


def receiver_companies():
    return frappe.get_all("Company", filters={NAME_FIELD: ["is", "set"], ROLE_FIELD: ["in", ["", None]]}, pluck="name")


def is_receiver(company):
    return bool(company) and company in receiver_companies() and company != head_company()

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


def _check_store(store, company):
    if not is_receiver(company) or store != store_of(company):
        frappe.throw(_("Only a store that buys from {0} accepts its invoices.").format(sender()))


def only_from_sender(doc, method=None):
    """Purchase Invoice / Purchase Order before_validate: stock into RG Shop-1 comes only from RG Spare."""
    company = doc.get("company")
    if doc.get("is_return") or not is_receiver(company) or doc.get("supplier") == sender():
        return
    warehouses = {r.get("warehouse") for r in doc.get("items") or []} | {doc.get("set_warehouse")}
    if store_of(company) in warehouses:
        frappe.throw(
            _("{0} gets its stock only from {1}. Choose supplier {1}, or use Accept from Store.").format(store_name(company), sender()),
            title=_("Not allowed"),
        )


def _is_store_sale(si):
    """A sale from one store to another store (the customer is named like a store, and it is not the seller itself)."""
    company = si.get("company") or _company()
    head = head_company()
    if not head or company != head:
        return False
    return si.get("customer") in {store_name(c) for c in receiver_companies()}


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


def _waiting(company):
    """The head company's sales invoices to this store (named like it) that have not been accepted (still in transit)."""
    head = head_company()
    rows = frappe.get_all(
        "Sales Invoice",
        filters={"customer": store_name(company), "company": head, "docstatus": 1, "is_return": 0},
        fields=["name", "customer", "company", "posting_date", "grand_total", "total_qty", "set_warehouse", "custom_accepted_pi"],
        order_by="posting_date asc, creation asc",
    )
    out = []
    for r in rows:
        if r.custom_accepted_pi and frappe.db.get_value("Purchase Invoice", r.custom_accepted_pi, "docstatus") == 1:
            continue
        r["seller"] = sender()
        out.append(r)
    return out


@frappe.whitelist(methods=["GET"])
def pending(store: str):
    """Sales invoices the head store made to this store and not yet accepted (the goods in transit)."""
    frappe.has_permission("Purchase Invoice", "create", throw=True)
    company = _company()
    _check_store(store, company)
    return [
        {"name": r.name, "posting_date": str(r.posting_date), "seller": r.seller, "qty": r.total_qty, "total": r.grand_total}
        for r in _waiting(company)
    ]


@frappe.whitelist(methods=["GET"])
def can_accept(company: str | None = None):
    """Allowed for the login of a store that buys from the head store (its own company decides, not the argument)."""
    mine = _company()
    return {"allowed": is_receiver(mine), "store": store_of(mine) if is_receiver(mine) else None}


@frappe.whitelist(methods=["POST"])
def accept(store: str, names: str):
    """Accept the chosen sales invoices: make and submit one purchase invoice for each, in this store's company."""
    frappe.has_permission("Purchase Invoice", "create", throw=True)
    company = _company()
    _check_store(store, company)
    chosen = json.loads(names) if isinstance(names, str) else list(names)
    waiting = {r.name: r for r in _waiting(company)}
    made = []
    for name in chosen:
        if name not in waiting:
            frappe.throw(_("{0} is not waiting for {1} (already accepted, or not made to it).").format(name, store_name(company)))
        seller = waiting[name].seller
        if not frappe.db.exists("Supplier", seller):
            frappe.get_doc({"doctype": "Supplier", "supplier_name": seller, "supplier_group": frappe.db.get_single_value(
                "Buying Settings", "supplier_group") or frappe.db.get_value("Supplier Group", {"is_group": 0}, "name")}).insert()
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
        # the head may sell items of any item group, and a store user is limited to their own item groups (User
        # Permission), so the purchase invoice is made as Administrator; the store user stays its owner
        user = frappe.session.user
        frappe.set_user("Administrator")
        try:
            pi.insert()
            pi.submit()
        finally:
            frappe.set_user(user)
        if user != "Administrator":
            frappe.db.set_value("Purchase Invoice", pi.name, "owner", user, update_modified=False)
        frappe.db.set_value("Sales Invoice", name, "custom_accepted_pi", pi.name, update_modified=False)
        _status(name, pi.name)
        made.append({"sales_invoice": name, "purchase_invoice": pi.name})
    return made


def only_head_supplier(doc, method=None):
    """Supplier before_insert: a store that buys from the head store (RG Shop-1) has that one supplier only."""
    if frappe.session.user == "Administrator" or not is_receiver(_company()):
        return
    if (doc.get("supplier_name") or doc.get("name") or "").strip() != sender():
        frappe.throw(_("{0} buys only from {1}, so {1} is its one supplier.").format(store_name(_company()), sender()),
                     title=_("Not allowed"))
