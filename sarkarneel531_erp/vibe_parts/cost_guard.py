"""Keeps buying prices away from people without a cost role (Cashier): Item Price rows of buying price lists
are hidden from lists, reports, search and the direct API.

Cost fields (incoming_rate, valuation_rate, basic_rate, stock_value...) are protected by permlevel 1 (Item, Bin,
Stock Ledger Entry) or by the private permlevel 7 on invoice lines (see cost_level.py); documents, lists and report
views then leave them out for users without a cost role.
Request hooks (before_request / after_request) and overriding whitelisted methods are refused by the code guard
as core changes, so pure-cost methods such as get_valuation_rate are not blocked here."""

import frappe

from sarkarneel531_erp.setup.setup_data import COST_VIEW_ROLES

# Executives buy, so they see buying prices too
BUYING_PRICE_ROLES = set(COST_VIEW_ROLES) | {"Sales and Purchase Executive", "Purchase User", "Purchase Manager", "Item Manager"}


def sees_costs(user=None):
    user = user or frappe.session.user
    if user == "Administrator":
        return True
    return bool(BUYING_PRICE_ROLES & set(frappe.get_roles(user)))


def apply_role_profile(doc, method=None):
    """User validate: make sure the roles of our role profiles are on the user (the profile applies on creation)."""
    from sarkarneel531_erp.setup.setup_data import ROLE_PROFILES

    names = []
    if doc.get("role_profile_name"):
        names.append(doc.role_profile_name)
    for row in doc.get("role_profiles") or []:
        if row.get("role_profile"):
            names.append(row.role_profile)
    have = {r.role for r in doc.get("roles") or []}
    for n in names:
        for role in ROLE_PROFILES.get(n, []):
            if role not in have and frappe.db.exists("Role", role):
                doc.append("roles", {"role": role})
                have.add(role)


def item_price_conditions(user=None):
    if sees_costs(user):
        return ""
    return (
        "(`tabItem Price`.`buying` = 0 and ifnull(`tabItem Price`.`price_list`, '') != 'Standard Buying' "
        "and ifnull(`tabItem Price`.`price_list`, '') not in (select name from `tabPrice List` where buying = 1))"
    )


def item_price_has_permission(doc, ptype=None, user=None):
    """True when allowed, False for a buying price the user may not see (this Frappe treats None as refused)."""
    if sees_costs(user):
        return True
    if doc.get("buying") or doc.get("price_list") == "Standard Buying":
        return False
    if doc.get("price_list") and frappe.db.get_value("Price List", doc.get("price_list"), "buying"):
        return False
    return True
