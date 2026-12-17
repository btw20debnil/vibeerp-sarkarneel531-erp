"""Customers stay one common list for every store; a customer can still be marked for one store, and a product line can
be kept for one store.

Customers: the field "Only for store" on a Customer. Empty (the usual case) means the customer is shared by every
store: RG Spare, RG Shop-1 and RG Panel bill the same customer, whose dues are all kept in RG Spare's ledger (see
customer_ledger_store.py and inter_store.py). A customer marked for a store (like a store's own walk-in customer) is seen
only by that store's logins; the shared customers are seen by all. RG Spare, the owner and managers (users with no store)
see every customer.

Product lines: the field "Sold only at store" on an Item Group. Items of such a group can be picked and billed only by
logins of that store (and by RG Spare and the owner). The item box leaves them out for other stores, and a bill that
still carries one is refused. A group with the field empty is for every store.

Same convention as the other scopes: has_permission must return True or False, never None."""

import frappe
from frappe import _
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

from sarkarneel531_erp.vibe_parts.credit_sale_store import user_store
from sarkarneel531_erp.vibe_parts.customer_ledger_store import ledger_store
from sarkarneel531_erp.vibe_parts.sales_scope import _company

FIELD = "custom_only_for_store"


def _my_store(user=None):
    """The store a login is limited to, or None for RG Spare, the owner and managers."""
    store = user_store(_company(), user or frappe.session.user)
    return None if (not store or store == ledger_store()) else store


# --- customers -----------------------------------------------------------------------------------------------------
def customer_conditions(user=None):
    store = _my_store(user)
    if not store:
        return ""
    return f"ifnull(`tabCustomer`.`{FIELD}`, '') in ('', {frappe.db.escape(store)})"


def customer_has_permission(doc, ptype=None, user=None):
    """True when allowed, False for a customer marked for another store."""
    store = _my_store(user)
    if not store:
        return True
    mark = doc.get(FIELD)
    return not mark or mark == store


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
                    "description": "Leave empty: every store bills this customer. Set it only for a store's own walk-in customer.",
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
