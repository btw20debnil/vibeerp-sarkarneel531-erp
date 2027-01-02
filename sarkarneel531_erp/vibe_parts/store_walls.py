"""The last gaps between the stores (found by an audit of every list, search and report, 2026-12-19). A store login, RG Spare's
included, sees only its own store and what is shared with it (store_sharing.py). Here:
- Item Price: only of the items the login can see.
- Contact and Address: not another store's customers or suppliers, and not other people's logins.
- Reports, on screen and as a download: a company, warehouse, item, customer or supplier the login may not see is refused as
  a filter. (Most ERPNext reports check this themselves; Stock Projected Qty and Item Price Stock do not.)
The Administrator and System Managers are not limited."""
import frappe
from frappe import _
from frappe.utils import cstr

from sarkarneel531_erp.vibe_parts.company_stores import user_company
from sarkarneel531_erp.vibe_parts.store_sharing import MARK, conditions, has_perm, mark_values, my_store, visible_stores

FILTERS = {"company": "Company", "warehouse": "Warehouse", "item_code": "Item", "item": "Item", "customer": "Customer", "supplier": "Supplier"}


def visible_items(codes, user=None):
    """The given items without those of stores this login may not see (order kept)."""
    store = my_store(user)
    codes = list(codes)
    if not store or not codes:
        return codes
    ok = set(frappe.get_all("Item", filters={"name": ["in", codes], MARK["Item"]: ["in", mark_values("Item", visible_stores("Item", store))]},
                            pluck="name"))
    return [c for c in codes if c in ok]


def item_price_conditions(user=None):
    cond = conditions("Item", user)
    return f"`tabItem Price`.`item_code` in (select `tabItem`.`name` from `tabItem` where {cond})" if cond else ""


def item_price_has_permission(doc, ptype=None, user=None):
    if not my_store(user) or not doc.get("item_code"):
        return True
    return bool(visible_items([doc.item_code], user))


def _linked_elsewhere(doctype, user):
    """SQL: this contact / address belongs to a customer or supplier the login may not see."""
    parts = []
    for kind, unmarked in (("Customer", True), ("Supplier", False)):
        cond = conditions(kind, user, allow_unmarked=unmarked)
        parts.append(f"exists (select 1 from `tabDynamic Link` dl where dl.parenttype = '{doctype}' and dl.parent = `tab{doctype}`.`name` "
                     f"and dl.link_doctype = '{kind}' and dl.link_name not in (select `tab{kind}`.`name` from `tab{kind}` where {cond}))")
    return "(" + " or ".join(parts) + ")"


def contact_conditions(user=None):
    user = user or frappe.session.user
    if not my_store(user):
        return ""
    me = frappe.db.escape(user)
    # the contact Frappe makes for every login: known by its user box or, when that is empty, by the login's email
    someone = f"exists (select 1 from `tabUser` u where u.name != {me} and u.name in (`tabContact`.`user`, `tabContact`.`email_id`))"
    email = (f"exists (select 1 from `tabContact Email` ce join `tabUser` u on u.name = ce.email_id where ce.parent = `tabContact`.`name` "
             f"and u.name != {me})")
    return f"(not {someone} and not {email} and not {_linked_elsewhere('Contact', user)})"


def address_conditions(user=None):
    user = user or frappe.session.user
    return f"(not {_linked_elsewhere('Address', user)})" if my_store(user) else ""


def party_record_has_permission(doc, ptype=None, user=None):
    user = user or frappe.session.user
    if not my_store(user):
        return True
    if doc.doctype == "Contact":
        known = {doc.get("user"), doc.get("email_id"), *(e.email_id for e in doc.get("email_ids") or [])} - {None, "", user}
        if known and frappe.db.exists("User", {"name": ["in", list(known)]}):
            return False
    for link in doc.get("links") or []:
        if link.link_doctype in ("Customer", "Supplier") and link.link_name and frappe.db.exists(link.link_doctype, link.link_name):
            party = frappe.get_cached_doc(link.link_doctype, link.link_name)
            if not has_perm(link.link_doctype, party, user, allow_unmarked=link.link_doctype == "Customer"):
                return False
    return True


def check_report_filters(filters):
    """Refuse a report asked for another store; a report with no company is run for the login's own."""
    if not my_store() or not isinstance(filters, dict):
        return filters
    for field, doctype in FILTERS.items():
        value = filters.get(field)
        for name in value if isinstance(value, (list, tuple)) else [value]:
            name = cstr(name).strip()
            if name and frappe.db.exists(doctype, name) and not _may_see(doctype, name):
                frappe.throw(_("{0} {1} belongs to another store.").format(_(doctype), frappe.bold(name)), frappe.PermissionError)
    return filters


def _may_see(doctype, name):
    mine = user_company()
    if doctype == "Company":
        return name == mine
    if doctype == "Warehouse":
        return frappe.db.get_value("Warehouse", name, "company") == mine
    return bool(frappe.has_permission(doctype, "read", doc=name) or frappe.has_permission(doctype, "select", doc=name))


REPORT_CALLS = {"frappe.desk.query_report.run", "frappe.desk.query_report.export_query"}


def check_report_request():
    """A report, on the screen or as a download: another store's company, warehouse, item or party is refused. Frappe calls
    this for every request once it knows the login (auth_hooks); ERPNext's own report then runs as it is."""
    request, form = getattr(frappe.local, "request", None), frappe.local.form_dict
    asked = {form.get("cmd"), *(request.path if request else "").split("/")}
    if not asked & REPORT_CALLS or not my_store():
        return
    filters = frappe.parse_json(form.get("filters") or "{}")
    if isinstance(filters, dict):
        form["filters"] = frappe.as_json(_for_report(form.get("report_name"), dict(filters)))


def _for_report(report_name, filters):
    check_report_filters(filters)
    if my_store():
        if report_name == "Stock Projected Qty" and not filters.get("company"):
            filters["company"] = user_company()
        if report_name == "Item Price Stock" and not filters.get("item_code"):
            frappe.throw(_("Choose an item first."))
    return filters
