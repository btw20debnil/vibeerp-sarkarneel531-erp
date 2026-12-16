"""Store B keeps its own customers; Store C (or any store) can keep its own product lines.

Customers: the field "Only for store" on a Customer. A customer with it empty is shared (Store A and Store C use the
one list). A Store B login sees only the customers marked Store B (its own walk-in customer is one) and never the shared
list; a Store C login sees the shared customers and its own, not Store B's. Store A, the owner and managers (users with
no store) see every customer. A customer made by a Store B login is marked Store B by itself.

Product lines: the field "Sold only at store" on an Item Group. Items of such a group can be picked and billed only by
logins of that store (and by Store A and the owner). The item box leaves them out for other stores, and a bill that
still carries one is refused. A group with the field empty is for every store, as now.

Same convention as the other scopes: has_permission must return True or False, never None."""

import frappe
from frappe import _
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

from sarkarneel531_erp.vibe_parts.credit_sale_store import user_store
from sarkarneel531_erp.vibe_parts.customer_ledger_store import LEDGER_STORE
from sarkarneel531_erp.vibe_parts.sales_scope import _company

FIELD = "custom_only_for_store"
# the store whose customers are kept apart from the shared list
OWN_ONLY = {"Store B - RGS"}


def _my_store(user=None):
    """The store a login is limited to, or None for Store A, the owner and managers."""
    store = user_store(_company(), user or frappe.session.user)
    return None if (not store or store == LEDGER_STORE) else store


# --- customers -----------------------------------------------------------------------------------------------------
def customer_conditions(user=None):
    store = _my_store(user)
    if not store:
        return ""
    s = frappe.db.escape(store)
    if store in OWN_ONLY:
        return f"`tabCustomer`.`{FIELD}` = {s}"
    return f"ifnull(`tabCustomer`.`{FIELD}`, '') in ('', {s})"


def customer_has_permission(doc, ptype=None, user=None):
    """True when allowed, False for a customer kept for another store."""
    store = _my_store(user)
    if not store:
        return True
    mark = doc.get(FIELD)
    if doc.is_new() and not mark:
        return True  # marked by set_customer_store when saved
    if store in OWN_ONLY:
        return mark == store
    return not mark or mark == store


def set_customer_store(doc, method=None):
    """A new customer made by a Store B login belongs to Store B."""
    if not doc.is_new() or doc.get(FIELD):
        return
    store = _my_store()
    if store in OWN_ONLY:
        doc.set(FIELD, store)


# --- product lines -------------------------------------------------------------------------------------------------
def blocked_groups(user=None):
    """Item groups this login may not pick: the ones marked for another store."""
    store = _my_store(user)
    if not store:
        return []
    # plain read of the item group set-up (system settings, not user-supplied filters)
    marked = frappe.get_all("Item Group", filters={FIELD: ["is", "set"]}, fields=["name", FIELD])
    return [g.name for g in marked if g.get(FIELD) != store]


def check_items(doc, method=None):
    """A bill or order of a store cannot carry an item of a product line kept for another store."""
    blocked = blocked_groups()
    if not blocked:
        return
    codes = {r.item_code for r in doc.get("items") or [] if r.get("item_code")}
    if not codes:
        return
    bad = frappe.get_all("Item", filters={"name": ["in", list(codes)], "item_group": ["in", blocked]}, pluck="name")
    if bad:
        frappe.throw(
            _("{0} belongs to a product line sold only at another store.").format(", ".join(sorted(bad))),
            title=_("Not sold at this store"),
        )


# --- set-up --------------------------------------------------------------------------------------------------------
def setup():
    create_custom_fields(
        {
            "Customer": [
                {
                    "fieldname": FIELD,
                    "label": "Only for store",
                    "fieldtype": "Link",
                    "options": "Warehouse",
                    "insert_after": "customer_group",
                    "description": "Leave empty for a customer shared by Store A and Store C. Store B keeps its own customers.",
                }
            ],
            "Item Group": [
                {
                    "fieldname": FIELD,
                    "label": "Sold only at store",
                    "fieldtype": "Link",
                    "options": "Warehouse",
                    "insert_after": "parent_item_group",
                    "description": "Leave empty for a line every store sells. Set it for a line only one store sells.",
                }
            ],
        },
        update=True,
    )
    frappe.clear_cache(doctype="Customer")
    frappe.clear_cache(doctype="Item Group")
