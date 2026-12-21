"""Store admins rename their own store's items (the item name is the item's code here, so a new name is a rename).

- Frappe lets whoever may change an item rename it (the pencil next to its name). Store logins change items through
  the Item Manager role (Store A and Store C have it), and only their own store's items (store_sharing.item_has_permission);
  items another store shares with them can be used but not changed, so they show no pencil there.
- A store login cannot rename an item into one that already exists ("merge"): that would join two items, possibly
  another store's. The Administrator can.
- After a rename the alias search follows the new name. Bills already made keep the name they were made with."""
import frappe
from frappe import _

from sarkarneel531_erp.vibe_parts.store_sharing import my_store

def before_rename(doc, method=None, old=None, new=None, merge=False):
    if merge and my_store():
        frappe.throw(_("{0} already exists. Choose another name.").format(frappe.bold(new)), title=_("Name in use"))


def after_rename(doc, method=None, old=None, new=None, merge=False):
    from sarkarneel531_erp.vibe_parts.item_alias import SEARCH, search_text

    if not frappe.get_meta("Item").has_field(SEARCH):
        return
    item_name, aliases = frappe.db.get_value("Item", new, ["item_name", "custom_aliases"])
    frappe.db.set_value("Item", new, SEARCH, search_text(aliases, item_name, new), update_modified=False)
