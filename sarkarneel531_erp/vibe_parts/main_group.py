"""Main group on Item: the top group an item sits under (the bold group above the brand
group in the owner's Tally list, e.g. VOL FLEX above LG VOL). Filled by itself from the
item group tree; a group directly under the root is its own main group."""

import frappe
from frappe.query_builder import DocType


def _chain(item_group: str | None) -> list[str]:
    """The group and its parents up to (not including) the root, the group itself first."""
    out, group = [], item_group
    for _ in range(20):  # the tree is shallow; the limit only guards against a broken tree
        if not group:
            break
        parent = frappe.db.get_value("Item Group", group, "parent_item_group")
        if not parent:
            break  # group is the root
        out.append(group)
        group = parent
    return out


def store_group_of(item_group: str | None) -> str | None:
    """The top group above the main group when it is named like a Company (RG Spare, RG Panel): the store the group
    belongs to. None when the tree has no store level."""
    chain = _chain(item_group)
    top = chain[-1] if chain else None
    return top if top and frappe.db.exists("Company", top) else None


def main_group_of(item_group: str | None) -> str | None:
    """The group under the store group (or under the root when the tree has no store level) that holds this group."""
    chain = _chain(item_group)
    if not chain:
        return item_group
    if len(chain) >= 2 and frappe.db.exists("Company", chain[-1]):
        return chain[-2]
    return chain[-1] if not frappe.db.exists("Company", chain[-1]) else None


def fill(doc, method=None):
    doc.main_group = main_group_of(doc.item_group)
    doc.custom_store_group = store_group_of(doc.item_group)


def _refresh(groups: list[str]):
    item = DocType("Item")
    for group in groups:
        main = main_group_of(group)
        store = store_group_of(group)
        q = frappe.qb.update(item).set(item.main_group, main).set(item.custom_store_group, store).where(item.item_group == group)
        q.run()


def _below(group: str) -> list[str]:
    """The group and every group under it, found by walking the parent links (the tree's own left/right numbers are
    not brought up to date yet when a group has just been moved)."""
    found, queue = [group], [group]
    while queue:
        kids = frappe.get_all("Item Group", filters={"parent_item_group": ["in", queue]}, pluck="name")
        queue = [k for k in kids if k not in found]
        found += queue
    return found


def on_group_update(doc, method=None):
    """A group moved under another parent: its items, and those of the groups below it, follow."""
    if not doc.has_value_changed("parent_item_group"):
        return
    _refresh(_below(doc.name))


def backfill():
    try:
        from sarkarneel531_erp.vibe_parts.store_sharing import setup

        setup()  # the store mark field must exist before items are refreshed
        _refresh(frappe.get_all("Item Group", pluck="name"))
    except Exception:
        frappe.log_error(title="Main group backfill failed")
        raise
