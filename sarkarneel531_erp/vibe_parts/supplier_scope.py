"""Suppliers by store. A Supplier carries the store that made it (the field "Store"). A RG Shop-1 or RG Panel login can add any
supplier, but sees only the suppliers of their own store; RG Spare (the head company), the owner and System Managers see
every supplier. A supplier made by RG Spare is marked RG Spare.

No store name is written here: the store is the store name of the login's company (see company_stores.py), and the
head company is the one whose Store role is Head. A login with no store, or with an old supplier that has no mark, sees
nothing it did not make. Same convention as the other scopes: has_permission must return True or False, never None.
Viberp."""
import frappe
from frappe.core.doctype.user_permission.user_permission import get_user_permissions
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

from sarkarneel531_erp.vibe_parts.company_stores import head_company, store_name

FIELD = "custom_supplier_store"


def setup():
    create_custom_fields(
        {"Supplier": [{"fieldname": FIELD, "fieldtype": "Data", "label": "Store", "insert_after": "supplier_group",
                       "read_only": 1, "no_copy": 1,
                       "description": "The store that added this supplier. A RG Shop-1 or C login sees only its own store's suppliers."}]},
        update=True,
    )
    frappe.clear_cache(doctype="Supplier")


def _company(user):
    """The login's company: the default Company User Permission, else its only one."""
    perms = get_user_permissions(user).get("Company") or []
    default = [p.get("doc") for p in perms if p.get("is_default")]
    names = {p.get("doc") for p in perms}
    return default[0] if default else (names.pop() if len(names) == 1 else None)


def _my_store(user=None):
    """The store a login is limited to, or None when it sees every supplier (owner, System Manager, head store)."""
    user = user or frappe.session.user
    if user == "Administrator" or "System Manager" in frappe.get_roles(user):
        return None
    company = _company(user)
    if not company or company == head_company():
        return None
    return store_name(company) or "-"  # "-": a login with no store sees no marked supplier


def supplier_conditions(user=None):
    store = _my_store(user)
    return f"ifnull(`tabSupplier`.`{FIELD}`, '') = {frappe.db.escape(store)}" if store else ""


def supplier_has_permission(doc, ptype=None, user=None):
    store = _my_store(user)
    if not store:
        return True
    if doc.get("__islocal") or not doc.get("creation"):  # a new supplier being added
        return True
    return doc.get(FIELD) == store


def mark_store(doc, method=None):
    """Supplier before_insert: the supplier is marked with the store of the login that adds it."""
    user = frappe.session.user
    store = _my_store(user)
    if store:
        doc.set(FIELD, store)
    elif not doc.get(FIELD):
        head = head_company()
        company = _company(user) or head
        doc.set(FIELD, store_name(company) if company else "")
