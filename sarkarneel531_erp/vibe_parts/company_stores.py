"""Which company is which store. Each store is its own company (its own books). Two fields on Company say how, so no
company or store name is written in code:

    Store name   "RG Spare", "RG Panel" ... (the name used in "RG Spare Current Account" and in the store's warehouse)
    Store role   Head: the company that keeps the customers' dues (RG Spare).
                 Branch: a company whose credit sales move to the head company (RG Panel).
                 Empty: a company outside this rule (RG Shop-1 until its own rules are set up).

A store's warehouse and cost centre are named "<Store name> - <company abbreviation>"."""

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

NAME_FIELD = "custom_store_name"
ROLE_FIELD = "custom_store_role"
HEAD, BRANCH = "Head", "Branch"


def user_company(user=None):
    """The company a login works in: its default Company User Permission, else its only one, else the site default.
    (Frappe's own "default company" is not set from a User Permission here, so a RG Shop-1 login fell back to RG Spare.)"""
    from frappe.core.doctype.user_permission.user_permission import get_user_permissions

    user = user or frappe.session.user
    perms = get_user_permissions(user).get("Company") or []
    default = [p.get("doc") for p in perms if p.get("is_default")]
    names = {p.get("doc") for p in perms}
    mine = default[0] if default else (next(iter(names)) if len(names) == 1 else None)
    return mine or frappe.defaults.get_user_default("Company") or frappe.db.get_single_value("Global Defaults", "default_company")


def head_company():
    return frappe.db.get_value("Company", {ROLE_FIELD: HEAD}, "name")


def branch_companies():
    if not head_company():
        return []
    return frappe.get_all("Company", filters={ROLE_FIELD: BRANCH}, pluck="name", order_by="name")


def is_branch(company):
    return bool(company) and bool(head_company()) and frappe.db.get_value("Company", company, ROLE_FIELD) == BRANCH


def store_name(company):
    """"RG Panel" for the company that is RG Panel."""
    return frappe.db.get_value("Company", company, NAME_FIELD) or ""


def store_of(company):
    """The company's store warehouse (also its cost centre), e.g. "RG Panel - RGP"; None when it has none."""
    name = store_name(company) if company else ""
    if not name:
        return None
    full = f"{name} - {frappe.get_cached_value('Company', company, 'abbr')}"
    return full if frappe.db.exists("Warehouse", full) else None


def company_of_store(warehouse):
    return frappe.db.get_value("Warehouse", warehouse, "company") if warehouse else None


def setup():
    create_custom_fields(
        {
            "Company": [
                {"fieldname": "custom_store_section", "fieldtype": "Section Break", "label": "Store", "insert_after": "company_name"},
                {"fieldname": NAME_FIELD, "fieldtype": "Data", "label": "Store name", "insert_after": "custom_store_section",
                 "description": "Like RG Spare. The company's store warehouse and cost centre are named RG Spare - ABBR."},
                {"fieldname": ROLE_FIELD, "fieldtype": "Select", "label": "Store role", "options": f"\n{HEAD}\n{BRANCH}",
                 "insert_after": NAME_FIELD,
                 "description": "Head keeps the customers' dues. Branch moves its credit sales to the Head. Empty: not in this rule."},
            ]
        },
        update=True,
    )
    frappe.clear_cache(doctype="Company")


@frappe.whitelist(methods=["GET"])
def my_companies():
    """Read-only: the login's own company and how many companies it may see (for the list screens' default Company filter)."""
    from frappe.core.doctype.user_permission.user_permission import get_user_permissions

    n = len({p.get("doc") for p in get_user_permissions(frappe.session.user).get("Company") or []})
    return {"company": user_company(), "count": n}
