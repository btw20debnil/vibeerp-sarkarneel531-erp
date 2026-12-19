"""General Ledger gets a Voucher Type filter (the Day Book already has one), for example to show only Sales Invoices.
The filter is taken out of the report's filters and added to its SQL conditions, so the opening balance, totals and
running balance are worked out by ERPNext on the chosen vouchers only."""
import frappe
from frappe.desk import query_report

_FLAG = "vibe_gl_voucher_type"
_patched = False


def _patch():
    global _patched
    if _patched:
        return
    from erpnext.accounts.report.general_ledger import general_ledger as gl

    original = gl.get_conditions

    def get_conditions(filters):
        base = original(filters)
        vt = frappe.local.flags.get(_FLAG)
        if vt:
            base = (base + " " if base else "") + f"and voucher_type = {frappe.db.escape(vt)}"
        return base

    gl.get_conditions = get_conditions
    _patched = True


@frappe.whitelist()
@frappe.read_only()
def run(report_name: str, filters=None, user=None, ignore_prepared_report: bool = False, custom_columns=None,
        is_tree: bool = False, parent_field=None, are_default_filters: bool = True, js_filters=None):
    """ERPNext's own report run, with the General Ledger's Voucher Type filter handled first."""
    from sarkarneel531_erp.vibe_parts.store_walls import _for_report

    flt = frappe.parse_json(filters) if isinstance(filters, str) else (filters or {})
    if isinstance(flt, dict):
        flt = _for_report(report_name, dict(flt))  # another store's company, warehouse, item or party is refused
    vt = flt.get("voucher_type") if report_name == "General Ledger" and isinstance(flt, dict) else None
    if vt:
        _patch()
        flt = dict(flt)
        flt.pop("voucher_type")
        frappe.local.flags[_FLAG] = vt
    else:
        frappe.local.flags[_FLAG] = None
    out = query_report.run(report_name, filters=flt, user=user, ignore_prepared_report=ignore_prepared_report,
                           custom_columns=custom_columns, is_tree=is_tree, parent_field=parent_field,
                           are_default_filters=are_default_filters, js_filters=js_filters)
    if report_name == "General Ledger":
        _add_send_column(out, flt.get("company"))
    return out


def _add_send_column(out, company):
    """A "Send to head store" column before Voucher No: on a Branch company's customer rows of a Sales Invoice it holds
    send:<invoice> (not sent yet: the screen shows a Submit button) or sent."""
    from sarkarneel531_erp.vibe_parts.company_stores import branch_companies, store_name, head_company
    from sarkarneel531_erp.vibe_parts.inter_store import LEG, SOURCE, STORE_SIDE

    if not company or company not in branch_companies() or not isinstance(out, dict) or not out.get("columns"):
        return
    cols = out["columns"]
    at = next((i for i, c in enumerate(cols) if isinstance(c, dict) and c.get("fieldname") == "voucher_no"), None)
    if at is None:
        return
    cols.insert(at, {"label": "Send to " + (store_name(head_company()) or "head store"), "fieldname": "vibe_send",
                     "fieldtype": "Data", "width": 130})
    rows = out.get("result") or []
    names = {r.get("voucher_no") for r in rows if isinstance(r, dict) and r.get("voucher_type") == "Sales Invoice" and r.get("party_type") == "Customer"}
    sent = set(frappe.get_all("Journal Entry", filters={SOURCE: ["in", list(names)], LEG: STORE_SIDE, "docstatus": 1}, pluck=SOURCE)) if names else set()
    for r in rows:
        if isinstance(r, dict) and r.get("voucher_no") in names and r.get("party_type") == "Customer":
            r["vibe_send"] = "sent" if r["voucher_no"] in sent else "send:" + r["voucher_no"]
