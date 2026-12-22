"""Which stores share which masters. Items, customers and suppliers can be common to some stores and separate for others
(for example RG Spare and RG Panel share customers, RG Spare and RG Shop-1 share items, suppliers are each store's own).
The rule is kept on each Company in three boxes: "Shares items with", "Shares customers with", "Shares suppliers with"
(store names like RG Shop-1, one or more). Sharing works both ways: if RG Spare says it shares customers with RG Panel, RG Panel
sees RG Spare's customers too.

Every item, customer and supplier is marked with the store that added it (an item with its top item group, which is named
like the company, e.g. RG Spare). A RG Shop-1 or RG Panel login sees a record only when it is marked with its own store or
with a store that shares that kind of master with it. The Administrator and System Managers are not
limited here; on their lists a Store box (vibe_store_picker_list.js) opens on their own store and can show another store
or all. No store or company name is written here: everything comes from the Company boxes.
Same convention as the other scopes: has_permission must return True or False, never None. Viberp."""
import re

import frappe
from frappe import _
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

from sarkarneel531_erp.vibe_parts.company_stores import NAME_FIELD, head_company, store_name, user_company

SHARE = {"Item": "custom_share_items", "Customer": "custom_share_customers", "Supplier": "custom_share_suppliers"}
MARK = {"Item": "custom_store_group", "Customer": "custom_customer_store", "Supplier": "custom_supplier_store"}


def setup():
    create_custom_fields(
        {
            "Company": [
                {"fieldname": "custom_share_section", "fieldtype": "Section Break", "label": "Common with other stores",
                 "insert_after": "custom_store_role"},
                {"fieldname": SHARE["Item"], "fieldtype": "Small Text", "label": "Shares items with", "insert_after": "custom_share_section",
                 "description": "Store names (like RG Shop-1), one per line. Both stores then see each other's items."},
                {"fieldname": SHARE["Customer"], "fieldtype": "Small Text", "label": "Shares customers with",
                 "insert_after": SHARE["Item"], "description": "Store names, one per line."},
                {"fieldname": SHARE["Supplier"], "fieldtype": "Small Text", "label": "Shares suppliers with",
                 "insert_after": SHARE["Customer"], "description": "Store names, one per line."},
            ],
            "Customer": [{"fieldname": MARK["Customer"], "fieldtype": "Data", "label": "Store", "insert_after": "customer_group",
                          "read_only": 1, "no_copy": 1, "description": "The store that added this customer."}],
            "Supplier": [{"fieldname": MARK["Supplier"], "fieldtype": "Data", "label": "Store", "insert_after": "supplier_group",
                          "read_only": 1, "no_copy": 1, "description": "The store that added this supplier."}],
            "Item": [{"fieldname": MARK["Item"], "fieldtype": "Data", "label": "Store group (top)", "insert_after": "item_group",
                      "read_only": 1, "no_copy": 1, "description": "The top of the group tree, named like the store's company."}],
        },
        update=True,
    )
    for dt in ("Company", "Customer", "Supplier", "Item"):
        frappe.clear_cache(doctype=dt)


def _names(text):
    return [x.strip() for x in re.split(r"[,\n;]+", text or "") if x.strip()]


def visible_stores(kind, store):
    """The store and every store that shares this kind of master with it (either way)."""
    out = {store}
    for c in frappe.get_all("Company", fields=[NAME_FIELD, SHARE[kind]]):
        s = c.get(NAME_FIELD)
        if not s:
            continue
        partners = set(_names(c.get(SHARE[kind])))
        if s == store:
            out |= partners
        elif store in partners:
            out.add(s)
    return out


def my_store(user=None):
    """The store a login is limited to, or None when it is not limited (the Administrator and System Managers).
    RG Spare's own logins are limited like every other store: only RG Spare's records and what is shared with it."""
    user = user or frappe.session.user
    if user == "Administrator" or "System Manager" in frappe.get_roles(user):
        return None
    company = user_company(user)
    if not company:
        return None
    return store_name(company) or None


def mark_values(kind, stores):
    """What the mark holds for these stores: the store name, or for items the company (the top item group)."""
    if kind != "Item":
        return sorted(stores)
    return sorted(c for c in (frappe.db.get_value("Company", {NAME_FIELD: s}, "name") for s in stores) if c)


def conditions(kind, user=None, allow_unmarked=False):
    store = my_store(user)
    if not store:
        return ""
    vals = mark_values(kind, visible_stores(kind, store)) + ([""] if allow_unmarked else [])
    inn = ", ".join(frappe.db.escape(v) for v in vals) or "''"
    cond = f"ifnull(`tab{kind}`.`{MARK[kind]}`, '') in ({inn})"
    if kind in ("Customer", "Supplier"):  # a store never sees itself as a party (it is one only in other stores' books)
        cond += f" and `tab{kind}`.`name` != {frappe.db.escape(store)}"
    return cond


def has_perm(kind, doc, user=None, allow_unmarked=False):
    store = my_store(user)
    if not store or doc.get("__islocal") or not doc.get("creation"):
        return True
    if kind in ("Customer", "Supplier") and doc.get("name") == store:
        return False
    mark = doc.get(MARK[kind]) or ""
    if not mark:
        return allow_unmarked
    return mark in mark_values(kind, visible_stores(kind, store))


def customer_conditions(user=None):
    return conditions("Customer", user, allow_unmarked=True)  # a customer with no mark (like Walk-in) is common to all


def customer_has_permission(doc, ptype=None, user=None):
    return has_perm("Customer", doc, user, allow_unmarked=True)


def supplier_conditions(user=None):
    return conditions("Supplier", user)


def supplier_has_permission(doc, ptype=None, user=None):
    return has_perm("Supplier", doc, user)


def item_conditions(user=None):
    return conditions("Item", user)


CHANGE = {"write", "rename", "delete", "cancel", "submit", "amend"}


def item_has_permission(doc, ptype=None, user=None):
    """Items shared by another store can be seen and used, but only the login's own store's items can be changed."""
    if ptype in CHANGE:
        store = my_store(user)
        if store and not doc.get("__islocal") and doc.get("creation"):
            return (doc.get(MARK["Item"]) or "") in mark_values("Item", {store})
    return has_perm("Item", doc, user)


def item_group_conditions(user=None):
    """A limited login sees only the item groups under the top groups of its visible stores."""
    store = my_store(user)
    if not store:
        return ""
    tops = mark_values("Item", visible_stores("Item", store))
    inn = ", ".join(frappe.db.escape(v) for v in tops) or "''"
    return (
        "(`tabItem Group`.`parent_item_group` is null or `tabItem Group`.`parent_item_group` = '' or exists (select 1 from `tabItem Group` t "
        f"where t.name in ({inn}) and `tabItem Group`.lft >= t.lft and `tabItem Group`.rgt <= t.rgt))"
    )


def item_group_has_permission(doc, ptype=None, user=None):
    store = my_store(user)
    if not store or doc.get("__islocal") or not doc.get("creation") or not doc.get("parent_item_group"):
        return True
    from sarkarneel531_erp.vibe_parts.main_group import store_group_of

    top = store_group_of(doc.get("name"))
    return (top or "") in mark_values("Item", visible_stores("Item", store))


def mark_store(doc, method=None):
    """Customer / Supplier before_insert: marked with the store of the login that adds it."""
    kind = doc.doctype
    if doc.get(MARK[kind]):
        return
    company = user_company()
    doc.set(MARK[kind], (store_name(company) if company else "") or "")


@frappe.whitelist(methods=["GET"])
def picker():
    """For the Store box on the lists of a login that is not limited: its own store and the other stores."""
    if my_store():
        return {}
    company = user_company()
    own = store_name(company) if company else ""
    stores = [c[NAME_FIELD] for c in frappe.get_all("Company", fields=[NAME_FIELD], order_by="name") if c.get(NAME_FIELD)]
    return {"own": own, "stores": stores}


@frappe.whitelist(methods=["GET"])
def scope_filter(doctype: str, store: str):
    """The list filter for the Store box: the store's own records and those shared with it. Empty for "All stores",
    and for a limited login (its lists are already cut down by the permission rules)."""
    if doctype not in MARK or not store or store == "*" or my_store():
        return []
    vals = mark_values(doctype, visible_stores(doctype, store)) + ([""] if doctype == "Customer" else [])
    return [MARK[doctype], "in", vals]


@frappe.whitelist(methods=["GET"])
def suppliers_of_company(company: str):
    """Store marks of the suppliers a bill of this company may pick (the company's store and stores sharing suppliers with
    it). The supplier box on a purchase bill uses it, so even Store A sees only its own suppliers there by default."""
    store = store_name(company) if company else ""
    return sorted(visible_stores("Supplier", store)) if store else []


def _home_store(user=None):
    """The store of the login's own company, for every login but the owner (Administrator)."""
    user = user or frappe.session.user
    if user == "Administrator":
        return None
    company = user_company(user)
    return (store_name(company) if company else "") or None


@frappe.whitelist(methods=["GET", "POST"])
def search_link(doctype, txt, query=None, filters=None, page_length=10, searchfield=None, reference_doctype=None,
                ignore_user_permissions=False):
    """The pick-lists (link boxes) of Item, Customer and Supplier show the login's own store's records and those shared
    with it, unless the form already asks for a store (a purchase bill follows its Company). Everything else is ERPNext's
    own search_link."""
    from frappe.desk.search import search_link as original

    store = _home_store() if doctype in MARK else None
    if store:
        field = MARK[doctype]
        flt = frappe.parse_json(filters) if isinstance(filters, str) else filters
        has = (isinstance(flt, dict) and field in flt) or (
            isinstance(flt, (list, tuple)) and any(isinstance(f, (list, tuple)) and field in f for f in flt))
        if not has:
            vals = mark_values(doctype, visible_stores(doctype, store)) + ([""] if doctype == "Customer" else [])
            if isinstance(flt, dict):
                flt[field] = ["in", vals]
            else:
                flt = list(flt or []) + [[doctype, field, "in", vals]]
            filters = flt
    return original(doctype, txt, query=query, filters=filters, page_length=page_length, searchfield=searchfield,
                    reference_doctype=reference_doctype, ignore_user_permissions=ignore_user_permissions)
