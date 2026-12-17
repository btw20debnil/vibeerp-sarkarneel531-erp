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
    flt = frappe.parse_json(filters) if isinstance(filters, str) else (filters or {})
    vt = flt.get("voucher_type") if report_name == "General Ledger" and isinstance(flt, dict) else None
    if vt:
        _patch()
        flt = dict(flt)
        flt.pop("voucher_type")
        frappe.local.flags[_FLAG] = vt
    else:
        frappe.local.flags[_FLAG] = None
    return query_report.run(report_name, filters=flt, user=user, ignore_prepared_report=ignore_prepared_report,
                            custom_columns=custom_columns, is_tree=is_tree, parent_field=parent_field,
                            are_default_filters=are_default_filters, js_filters=js_filters)
