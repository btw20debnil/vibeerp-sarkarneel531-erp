"""Credit sales (desk Sales Invoice, not the counter) take stock out of a store and count in that store's profit.

A draft Sales Invoice that is not a counter bill, not a return and not made from a Delivery Note gets:
- Update Stock switched on, so the bill itself takes the goods out of stock (the plan's credit sale has no delivery step);
- its store: a user who belongs to a store (linked to its counter / POS Profile, else their default warehouse) always
  sells from that store: it is set by itself, on every line, whatever is typed. A user with no store (the owner) chooses
  it in Source Warehouse, or it is the one on the lines. With no store at all the bill is refused, so nothing posts to
  the general "Stores" location;
- every line on that store, then the store's cost centre (store_cost_centre).
ERPNext posts the stock and ledger entries itself on submit; nothing is written directly."""

import frappe
from frappe import _

from sarkarneel531_erp.vibe_parts.store_cost_centre import set_store_cost_centre


def _stores(company):
    """Warehouses that are stores: leaf warehouses with a cost centre of the same name (RG Spare - RGS ...)."""
    centres = set(frappe.get_all("Cost Center", filters={"company": company, "is_group": 0}, pluck="name"))
    warehouses = set(frappe.get_all("Warehouse", filters={"company": company, "is_group": 0, "disabled": 0}, pluck="name"))
    return centres & warehouses


def user_store(company, user=None):
    """The store of a user: the warehouse of the counter (POS Profile) they are linked to, else their default warehouse."""
    user = user or frappe.session.user
    if not company:
        return None
    stores = _stores(company)
    profiles = frappe.get_all(
        "POS Profile",
        filters=[["POS Profile User", "user", "=", user], ["company", "=", company], ["disabled", "=", 0]],
        fields=["warehouse", "`tabPOS Profile User`.`default` as is_default"],
        order_by="is_default desc",
    )
    for p in profiles:
        if p.warehouse in stores:
            return p.warehouse
    default = frappe.defaults.get_user_default("Warehouse", user=user)
    if default in stores:
        return default
    return next(iter(stores)) if len(stores) == 1 else None  # a company with one store: that is the login's store


def _applies(doc):
    if doc.docstatus != 0 or doc.get("is_pos") or doc.get("is_return") or doc.get("is_consolidated"):
        return False
    rows = doc.get("items") or []
    if not rows:
        return False
    # made from a Delivery Note: the stock already left there
    return not any(r.get("delivery_note") or r.get("dn_detail") for r in rows)


def apply(doc, method=None):
    if not _applies(doc):
        return
    stores = _stores(doc.company)
    mine = user_store(doc.company)
    if mine:
        store = mine
    else:
        store = doc.get("set_warehouse") if doc.get("set_warehouse") in stores else None
        if not store:
            on_lines = {r.warehouse for r in doc.items if r.get("warehouse") in stores}
            store = on_lines.pop() if len(on_lines) == 1 else None
    if not store:
        frappe.throw(
            _("Choose the store this bill is sold from in Source Warehouse (one of: {0}).").format(", ".join(sorted(stores))),
            title=_("Which store?"),
        )
    doc.update_stock = 1
    doc.set_warehouse = store
    for row in doc.items:
        if mine or row.get("warehouse") not in stores:
            row.warehouse = store
    set_store_cost_centre(doc)


@frappe.whitelist(methods=["GET"])
def my_store(company: str):
    """Read-only: the store the current user sells from, for a new credit bill."""
    frappe.has_permission("Sales Invoice", "create", throw=True)
    return user_store(company)
