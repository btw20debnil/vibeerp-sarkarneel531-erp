"""Store admins (RG Spare). A Store admin (RG Shop-1 or RG Panel) makes and manages the users of their own store, and sees no
one else. RG Spare's owner is a System Manager and sees and does everything, so nothing here limits that login.

- A Store admin sees only the users they made, and themselves.
- A Store admin can give a new user only a role that is marked "Store admin can give" on the Role and that the
  admin also holds. So a RG Shop-1 admin, who has no Item Manager, cannot hand it out, and nobody can hand out
  System Manager or Store Admin.
- A user made by a Store admin gets a copy of that admin's User Permissions (company, item, customer and supplier
  groups), so the new user sees only the same store. A System Manager can do the same for a new user by picking
  "Copy store limits from" (an existing store admin). Viberp."""
import frappe
from frappe import _

STORE_ADMIN = "Store Admin"
GRANT_FIELD = "custom_store_grantable"
COPY_FIELD = "custom_copy_limits_from"


def setup():
    from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

    create_custom_fields(
        {
            "Role": [{"fieldname": GRANT_FIELD, "fieldtype": "Check", "label": "Store admin can give", "insert_after": "disabled",
                      "description": "A Store admin may give this role to the users they make (only if they hold it themselves)."}],
            "User": [{"fieldname": COPY_FIELD, "fieldtype": "Link", "options": "User", "label": "Copy store limits from",
                      "insert_after": "enabled",
                      "description": "New user only: gets the same store limits (User Permissions) as this user."}],
        },
        update=True,
    )
    frappe.clear_cache(doctype="Role")
    frappe.clear_cache(doctype="User")


def is_store_admin(user=None):
    """A Store admin who is not also a System Manager."""
    roles = set(frappe.get_roles(user or frappe.session.user))
    return STORE_ADMIN in roles and "System Manager" not in roles


def _same_store_users(user):
    """The logins limited to this login's own company (and so its store)."""
    from sarkarneel531_erp.vibe_parts.company_stores import user_company

    return frappe.get_all("User Permission", filters={"allow": "Company", "for_value": user_company(user)}, pluck="user", distinct=True)


def _limited(user):
    from sarkarneel531_erp.vibe_parts.store_sharing import my_store

    return bool(my_store(user))


def user_conditions(user=None):
    """A store admin sees the users they made and themselves; any other store login only its own store's users."""
    user = user or frappe.session.user
    me = frappe.db.escape(user)
    if is_store_admin(user):
        return f"(`tabUser`.owner = {me} or `tabUser`.name = {me})"
    if _limited(user):
        same = ", ".join(frappe.db.escape(u) for u in _same_store_users(user)) or "''"
        return f"(`tabUser`.name = {me} or `tabUser`.name in ({same}))"
    return ""


def user_has_permission(doc, ptype=None, user=None):
    """True when allowed, False when not (this Frappe treats None as refused)."""
    user = user or frappe.session.user
    if is_store_admin(user):
        if doc.get("__islocal") or not doc.get("creation"):  # a new user being made
            return True
        return doc.get("name") == user or doc.get("owner") == user
    if _limited(user):
        return doc.get("name") == user or (ptype in (None, "read", "select") and doc.get("name") in _same_store_users(user))
    return True


@frappe.whitelist(methods=["GET", "POST"])
def grantable_roles():
    """The roles the logged-in store admin may give (empty for others: they are not limited here)."""
    actor = frappe.session.user
    if not is_store_admin(actor):
        return []
    return sorted(set(frappe.get_all("Role", filters={GRANT_FIELD: 1, "disabled": 0}, pluck="name")) & set(frappe.get_roles(actor)))


def check_roles(doc, method=None):
    """User validate: a Store admin may add only the roles marked "Store admin can give" that they hold themselves."""
    actor = frappe.session.user
    if not is_store_admin(actor):
        return
    before = set()
    old = doc.get_doc_before_save()
    if old:
        before = {r.role for r in old.get("roles") or []}
    now = {r.role for r in doc.get("roles") or []}
    allowed = set(frappe.get_all("Role", filters={GRANT_FIELD: 1, "disabled": 0}, pluck="name")) & set(frappe.get_roles(actor))
    extra = sorted(now - before - allowed)
    if extra:
        frappe.throw(
            _("You cannot give the role {0}. You can give: {1}.").format(", ".join(extra), ", ".join(sorted(allowed)) or _("none")),
            title=_("Role not allowed"),
        )
    if doc.is_new():
        doc.user_type = "System User"
        doc.send_welcome_email = 0
    # a store admin cannot change which menus a user gets (the RG Store module profile, store_menus.py)
    if old:
        doc.module_profile = old.module_profile
        doc.role_profile_name = old.role_profile_name
    elif frappe.db.exists("Module Profile", "RG Store"):
        doc.module_profile = "RG Store"


def copy_limits(doc, method=None):
    """User after_insert: the new user gets the same User Permissions as the Store admin who made them
    (or as the user picked in "Copy store limits from")."""
    actor = frappe.session.user
    source = actor if is_store_admin(actor) else doc.get(COPY_FIELD)
    if not source or source == doc.name:
        return
    for p in frappe.get_all(
        "User Permission", filters={"user": source},
        fields=["allow", "for_value", "is_default", "apply_to_all_doctypes", "applicable_for", "hide_descendants"],
    ):
        frappe.get_doc({"doctype": "User Permission", "user": doc.name, **p}).insert(ignore_permissions=True)
