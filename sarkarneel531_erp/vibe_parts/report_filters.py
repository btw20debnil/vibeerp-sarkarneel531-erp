"""General Ledger: a Voucher Type filter (the Day Book already has one), and which bills can still be sent to the head store."""
import frappe

VOUCHERS = {"Sales Invoice", "Purchase Invoice", "Payment Entry", "Journal Entry", "Stock Entry", "Delivery Note", "Purchase Receipt"}


def ledger_conditions(user=None, doctype=None):
    """The ledger opened with a Voucher Type shows only those entries. ERPNext adds this to its own conditions, so the opening
    balance, totals and running balance are its own, worked out on the chosen vouchers."""
    asked = frappe.form_dict if getattr(frappe.local, "form_dict", None) else {}
    if asked.get("report_name") != "General Ledger":
        return ""
    filters = frappe.parse_json(asked.get("filters") or "{}")
    chosen = filters.get("voucher_type") if isinstance(filters, dict) else None
    return f"`tabGL Entry`.`voucher_type` = {frappe.db.escape(chosen)}" if chosen in VOUCHERS else ""


@frappe.whitelist(methods=["GET", "POST"])
def sends(company: str, invoices: str | list):
    """For a Branch company's ledger: {invoice: "sent" or "send"}, and the head store's name. Empty for any other company."""
    from sarkarneel531_erp.vibe_parts.company_stores import branch_companies, head_company, store_name
    from sarkarneel531_erp.vibe_parts.inter_store import LEG, SOURCE, STORE_SIDE

    if company not in branch_companies():
        return {}
    names = frappe.parse_json(invoices) if isinstance(invoices, str) else invoices
    names = frappe.get_list("Sales Invoice", filters={"name": ["in", names], "company": company}, pluck="name", limit_page_length=0) if names else []
    sent = set(frappe.get_all("Journal Entry", filters={SOURCE: ["in", names], LEG: STORE_SIDE, "docstatus": 1}, pluck=SOURCE)) if names else set()
    return {"head": store_name(head_company()) or "", "invoices": {n: "sent" if n in sent else "send" for n in names}}


def before_download_job(method=None, kwargs=None, transaction_type=None):
    """A big ledger download is made in the background: its filters are put where ledger_conditions looks for them."""
    if method == "frappe.desk.query_report.run_export_query_job":
        form = (kwargs or {}).get("form_params") or {}
        frappe.local.form_dict = frappe._dict(report_name=form.get("report_name"), filters=form.get("filters"))
