"""What the stores see and may do (RG Spare). Safe to run again.

Hidden from store logins (every login that is not a System Manager; the Administrator keeps everything for setup):
- the Assets, Manufacturing and Projects modules (Timesheet belongs to Projects): out of the menus through the Module
  Profile "RG Store" (a user made later gets it too), and no role but System Manager may open their screens, so they
  cannot be reached by address either.
- Delivery Note and Delivery Trip: likewise only System Manager (stock moves with the invoices here), and the reports
  built on any closed screen.
- the Timesheet and Project boxes on bills.
Rights the shop floor needs:
- Sales User can make, submit and cancel Sales Invoices; Purchase User the same for Purchase Invoices
  (ERPNext keeps invoices for Accounts User only, so a plain sales or purchase login could not bill)."""
import frappe

from sarkarneel531_erp.vibe_parts.setters import make_property_setter

PROFILE = "RG Store"
BLOCKED = ["Assets", "Manufacturing", "Projects"]
CLOSED = ["Delivery Note", "Delivery Trip"]  # outside the blocked modules (they are Stock), closed the same way
KEEP_ROLES = {"System Manager", "Administrator"}
BILL_FIELDS = {
    "Sales Invoice": ["project", "time_sheet_list", "timesheets", "total_billing_hours", "total_billing_amount"],
    "Sales Order": ["project"],
    "Purchase Invoice": ["project"],
    "Purchase Order": ["project"],
}
BILL_RIGHTS = {
    ("Sales Invoice", "Sales User"): ["read", "write", "create", "submit", "cancel", "amend", "print", "email", "report"],
    ("Purchase Invoice", "Purchase User"): ["read", "write", "create", "submit", "cancel", "amend", "print", "email", "report"],
}


def setup():
    module_profile()
    for user in frappe.get_all("User", filters={"user_type": "System User", "enabled": 1, "name": ["not in", ["Administrator", "Guest"]]},
                               pluck="name"):
        give_profile(user)
    closed = [*CLOSED, *frappe.get_all("DocType", filters={"module": ["in", BLOCKED], "istable": 0}, pluck="name")]
    for doctype in closed:
        only_system_manager(doctype)
    # their reports too (Delivery Note Trends, Project Summary...): only System Manager
    for report in frappe.get_all("Report", filters={"ref_doctype": ["in", closed]}, pluck="name"):
        roles = {r.role for r in frappe.get_all("Has Role", filters={"parent": report, "parenttype": "Report"}, fields=["role"])}
        if roles != {"System Manager"}:
            frappe.db.delete("Has Role", {"parent": report, "parenttype": "Report", "role": ["!=", "System Manager"]})
            if "System Manager" not in roles:
                frappe.get_doc({"doctype": "Has Role", "parent": report, "parenttype": "Report", "parentfield": "roles",
                                "role": "System Manager"}).db_insert()
    for dt, fields in BILL_FIELDS.items():
        meta = frappe.get_meta(dt)
        for f in fields:
            if meta.has_field(f):
                make_property_setter(dt, f, "hidden", "1", "Check", validate_fields_for_doctype=False)
                make_property_setter(dt, f, "print_hide", "1", "Check", validate_fields_for_doctype=False)
    bill_rights()
    frappe.clear_cache()


def module_profile():
    blocked = [m for m in BLOCKED if frappe.db.exists("Module Def", m)]
    doc = frappe.get_doc("Module Profile", PROFILE) if frappe.db.exists("Module Profile", PROFILE) else frappe.new_doc("Module Profile")
    doc.module_profile_name = PROFILE
    if {r.module for r in doc.get("block_modules") or []} != set(blocked):
        doc.set("block_modules", [{"module": m} for m in blocked])
        doc.save(ignore_permissions=True) if not doc.is_new() else doc.insert(ignore_permissions=True)


def _is_store_login(user):
    roles = set(frappe.get_roles(user))
    return "System Manager" not in roles and user not in ("Administrator", "Guest")


def give_profile(user):
    """A store login without a module profile of its own gets RG Store."""
    if not _is_store_login(user) or frappe.db.get_value("User", user, "module_profile"):
        return
    doc = frappe.get_doc("User", user)
    doc.module_profile = PROFILE
    doc.flags.ignore_permissions = True
    doc.save(ignore_permissions=True)


def new_user(doc, method=None):
    """User before_insert: a new login (not a System Manager) starts with the RG Store menus."""
    roles = {r.role for r in doc.get("roles") or []}
    if doc.user_type in (None, "", "System User") and "System Manager" not in roles and not doc.get("module_profile") \
            and frappe.db.exists("Module Profile", PROFILE):
        doc.module_profile = PROFILE


def only_system_manager(doctype):
    """No role but System Manager keeps any right on this screen."""
    from frappe.permissions import add_permission, setup_custom_perms, update_permission_property

    others = {"role": ["not in", list(KEEP_ROLES)]}
    if frappe.db.exists("Custom DocPerm", {"parent": doctype}):
        if not frappe.db.exists("Custom DocPerm", {"parent": doctype, **others}):
            return  # done before
    elif not frappe.db.exists("DocPerm", {"parent": doctype, **others}):
        return
    setup_custom_perms(doctype)
    # System Manager's row first: with no custom rights left at all, Frappe would use ERPNext's own again
    if not frappe.db.exists("Custom DocPerm", {"parent": doctype, "role": "System Manager", "permlevel": 0}):
        add_permission(doctype, "System Manager", 0)
        for right in ("read", "write", "create", "delete"):
            update_permission_property(doctype, "System Manager", 0, right, 1)
    frappe.db.delete("Custom DocPerm", {"parent": doctype, **others})
    frappe.clear_cache(doctype=doctype)


def bill_rights():
    from frappe.permissions import add_permission, update_permission_property

    for (doctype, role), rights in BILL_RIGHTS.items():
        if not frappe.db.exists("Role", role):
            continue
        add_permission(doctype, role, 0)
        for right in rights:
            update_permission_property(doctype, role, 0, right, 1)
