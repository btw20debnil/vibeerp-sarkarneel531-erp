"""What the stores see and may do (RG Spare). Safe to run again.

Menus by role (every login that is not a System Manager; the Administrator keeps everything for setup):
- a Store Admin gets the Module Profile "RG Store": every module except the closed ones below.
- every other store login sees only the modules of its roles: Sales User the Selling module, Purchase User Buying,
  Stock User and Item Manager Stock, Accounts User Accounts (several roles: each one's modules). Worked out again
  whenever the user is saved, so a change of roles changes the menus.
Hidden from all store logins:
- the Assets, Manufacturing, Projects (Timesheet belongs to Projects) and Quality modules: out of the menus through the Module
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
ROLE_MODULES = {
    "Sales User": ["Selling"], "Sales Manager": ["Selling"], "Sales Master Manager": ["Selling"],
    "Purchase User": ["Buying"], "Purchase Manager": ["Buying"], "Purchase Master Manager": ["Buying"],
    "Stock User": ["Stock"], "Stock Manager": ["Stock"], "Item Manager": ["Stock"],
    "Accounts User": ["Accounts"], "Accounts Manager": ["Accounts"],
}
BLOCKED = ["Assets", "Manufacturing", "Projects", "Quality Management"]
HIDDEN_FOR_ALL = ["Quality"]  # workspaces out of the menus for everyone, the Administrator included (vibe_hide_closed_links.js)
CLOSED = ["Delivery Note", "Delivery Trip", "Quality Inspection", "Quality Inspection Template", "Quality Inspection Parameter",
          "Quality Inspection Parameter Group"]  # outside the blocked modules (they are Stock), closed the same way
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
    for ws in HIDDEN_FOR_ALL:
        if frappe.db.exists("Workspace", ws) and not frappe.db.get_value("Workspace", ws, "is_hidden"):
            frappe.db.set_value("Workspace", ws, "is_hidden", 1, update_modified=False)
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


def menu_modules():
    """Every module that has a menu (a public workspace)."""
    return sorted({m for m in frappe.get_all("Workspace", filters={"public": 1}, pluck="module") if m} | set(BLOCKED))


def set_menus(doc, method=None):
    """User validate: the menus follow the roles (see the top of this file)."""
    if doc.name in ("Administrator", "Guest") or doc.user_type not in (None, "", "System User"):
        return
    roles = {r.role for r in doc.get("roles") or []}
    if "System Manager" in roles or not frappe.db.exists("Module Profile", PROFILE):
        return
    if "Store Admin" in roles:
        if doc.module_profile != PROFILE:
            doc.module_profile = PROFILE
            doc.set("block_modules", [{"module": r.module} for r in frappe.get_doc("Module Profile", PROFILE).block_modules])
        return
    allowed = {m for role in roles for m in ROLE_MODULES.get(role, [])}
    doc.module_profile = None
    doc.set("block_modules", [{"module": m} for m in menu_modules() if m not in allowed])


def give_profile(user):
    """Existing store logins: menus by role, as set_menus does on save."""
    if not _is_store_login(user):
        return
    doc = frappe.get_doc("User", user)
    before = (doc.module_profile, sorted(r.module for r in doc.block_modules))
    set_menus(doc)
    if (doc.module_profile, sorted(r.module for r in doc.block_modules)) != before:
        doc.flags.ignore_permissions = True
        doc.save(ignore_permissions=True)


def new_user(doc, method=None):
    """User before_insert: a new login starts with the menus of its roles."""
    set_menus(doc)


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
