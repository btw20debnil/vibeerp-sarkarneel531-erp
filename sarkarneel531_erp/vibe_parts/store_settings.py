"""The RG Spare store settings, kept in code so a new install (or the Windows desktop) gets the same setup as the laptop.

What it sets, and when:
- Once per site (a marker is stored when it has run, so a person's later change is never undone by a migrate):
  Stock Settings: negative stock allowed (a sale can go ahead before the purchase is entered).
  Accounts Settings: Over Billing Allowance 1,000,000 % (an invoice may be billed at any rate against an order).
  The "Store Admin" role, its permission on User (a store admin makes users for their own store) and the list of roles a
  store admin may give (Item Manager, Stock User, Purchase User, Sales User, Accounts User).
- Every migrate, only where the box is still empty (so nothing a person typed is replaced), for the companies that exist:
  RG Spare is the Head and RG Panel is a Branch; RG Spare shares its customers with RG Panel and its items with RG Shop-1.
  Companies are made in the setup wizard, so on a brand new site this fills in on the first migrate after they exist.
Safe to run again."""
import frappe

MARKER = "vibe_store_settings_applied"
STORE_ADMIN = "Store Admin"
GRANTABLE = ["Item Manager", "Stock User", "Purchase User", "Sales User", "Accounts User"]
HEAD = "RG Spare"
BRANCHES = ["RG Panel"]
SHARES = {HEAD: {"custom_share_customers": "RG Panel", "custom_share_items": "RG Shop-1"}}


def setup():
    if not frappe.db.get_default(MARKER):
        apply_site_settings()
        frappe.db.set_default(MARKER, "1")
    line_by_line()
    apply_companies()
    frappe.db.commit()


def line_by_line():
    """When an item is picked, ERPNext 16 sends the whole document to the server and writes the whole answer back, over
    anything typed on any line in the meantime. Its older way (a box in Selling Settings) looks up that one line only.
    Switched on once per site; a person can switch it off again."""
    marker = "vibe_line_by_line"
    field = "use_legacy_js_reactivity"
    if frappe.db.get_default(marker) or not frappe.get_meta("Selling Settings").has_field(field):
        return
    frappe.db.set_single_value("Selling Settings", field, 1)
    frappe.db.set_default(marker, "1")


def apply_site_settings():
    frappe.db.set_single_value("Stock Settings", "allow_negative_stock", 1)
    frappe.db.set_single_value("Accounts Settings", "over_billing_allowance", 1000000)
    store_admin_role()


def store_admin_role():
    from frappe.permissions import add_permission, update_permission_property

    if not frappe.db.exists("Role", STORE_ADMIN):
        frappe.get_doc({"doctype": "Role", "role_name": STORE_ADMIN, "desk_access": 1}).insert(ignore_permissions=True)
    # a store admin makes and manages the users of their own store (store_admin.py limits which ones they see)
    for level, ptypes in ((0, ["read", "write", "create"]), (1, ["read", "write"])):
        add_permission("User", STORE_ADMIN, level)
        for ptype in ptypes:
            update_permission_property("User", STORE_ADMIN, level, ptype, 1)
    if frappe.get_meta("Role").has_field("custom_store_grantable"):
        for role in GRANTABLE:
            if frappe.db.exists("Role", role):
                frappe.db.set_value("Role", role, "custom_store_grantable", 1, update_modified=False)
    frappe.clear_cache()


def apply_companies():
    meta = frappe.get_meta("Company")
    role_field = "custom_store_role"
    if meta.has_field(role_field):
        if frappe.db.exists("Company", HEAD) and not frappe.db.get_value("Company", HEAD, role_field):
            frappe.db.set_value("Company", HEAD, role_field, "Head", update_modified=False)
        for name in BRANCHES:
            if frappe.db.exists("Company", name) and not frappe.db.get_value("Company", name, role_field):
                frappe.db.set_value("Company", name, role_field, "Branch", update_modified=False)
    for company, fields in SHARES.items():
        if not frappe.db.exists("Company", company):
            continue
        for field, value in fields.items():
            if meta.has_field(field) and not frappe.db.get_value("Company", company, field):
                frappe.db.set_value("Company", company, field, value, update_modified=False)
