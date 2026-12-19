"""A store login may see "RG Spare and every group under it". Frappe remembers that list for each login and, when a group is
added, forgets it only for the person who added it: the other stores would not see the new group's items until the cache was
cleared. So it is forgotten for everyone, once the change is saved."""
import frappe


def forget(doc=None, method=None, *args, **kwargs):
    frappe.db.after_commit.add(_forget)
    _forget()


def _forget():
    frappe.cache.delete_value("user_permissions")
