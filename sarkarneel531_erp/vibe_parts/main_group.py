"""Main group on Item: the top group an item sits under (the bold group above the brand
group in the owner's Tally list, e.g. VOL FLEX above LG VOL). Filled by itself from the
item group tree; a group directly under the root is its own main group."""

import frappe
from frappe.query_builder import DocType


def main_group_of(item_group: str | None) -> str | None:
    if not item_group:
        return None
    group = item_group
    for _ in range(20):  # the tree is shallow; the limit only guards against a broken tree
        parent = frappe.db.get_value("Item Group", group, "parent_item_group")
        if not parent:
            return group  # the root itself
        if not frappe.db.get_value("Item Group", parent, "parent_item_group"):
            return group  # parent is the root, so this group is the main group
        group = parent
    return group


def fill(doc, method=None):
    doc.main_group = main_group_of(doc.item_group)


def _refresh(groups: list[str]):
    item = DocType("Item")
    for group in groups:
        main = main_group_of(group)
        q = frappe.qb.update(item).set(item.main_group, main).where(item.item_group == group)
        if main:
            q = q.where((item.main_group.isnull()) | (item.main_group != main))
        q.run()


def on_group_update(doc, method=None):
    """A group moved under another parent: its items, and those of the groups below it, follow."""
    if not doc.has_value_changed("parent_item_group"):
        return
    lft, rgt = frappe.db.get_value("Item Group", doc.name, ["lft", "rgt"]) or (None, None)
    if lft is None:
        return
    below = frappe.get_all("Item Group", filters={"lft": [">=", lft], "rgt": ["<=", rgt]}, pluck="name")
    _refresh(below or [doc.name])


def backfill():
    try:
        _refresh(frappe.get_all("Item Group", pluck="name"))
    except Exception:
        frappe.log_error(title="Main group backfill failed")
        raise
