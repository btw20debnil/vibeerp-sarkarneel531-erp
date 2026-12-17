"""POS Closing Entry: cash denomination count, difference vs expected cash, and the
RG Shop-1 -> RG Spare cash settlement voucher on submit (runtime automation, not seed data)."""

import frappe
from frappe import _
from frappe.utils import flt

SETTLE_PROFILE = "RG Shop-1 POS"
VOUCHER = "Journal Entry"
DR_ACCOUNT = "Cash - RG Spare - RGS"
CR_ACCOUNT = "Cash - RG Shop-1 - RGS"
DR_CC = "RG Spare - RGS"
CR_CC = "RG Shop-1 - RGS"


def _cash_rows(doc):
    rows = []
    for r in doc.get("payment_reconciliation") or []:
        mop_type = frappe.get_cached_value("Mode of Payment", r.mode_of_payment, "type")
        if mop_type == "Cash" or (r.mode_of_payment or "").lower() == "cash":
            rows.append(r)
    return rows


def validate(doc, method=None):
    if doc.docstatus == 2:
        return
    rows = doc.get("cash_denominations") or []
    for r in rows:
        r.amount = flt(r.denomination) * flt(r.count)
    if rows:
        doc.counted_cash_total = sum(flt(r.amount) for r in rows)
    cash = _cash_rows(doc)
    if cash and flt(doc.get("counted_cash_total")) <= 0:
        frappe.throw(_("Please count the cash by denomination (or enter the counted cash total) before closing"))
    # ERPNext's expected_amount already includes the opening float; fall back to the opening float
    expected = 0
    for r in cash:
        expected += flt(r.expected_amount) or flt(r.opening_amount)
    doc.difference_vs_expected_cash = flt(doc.get("counted_cash_total")) - expected


def on_submit(doc, method=None):
    if doc.pos_profile != SETTLE_PROFILE:
        return
    amount = flt(doc.get("counted_cash_total"))
    if amount <= 0:
        return
    remark = f"Cash settlement for POS Closing Entry {doc.name}"
    if frappe.db.exists(VOUCHER, {"user_remark": remark, "docstatus": ["!=", 2]}):
        return
    for acc in (DR_ACCOUNT, CR_ACCOUNT):
        if not frappe.db.exists("Account", acc):
            frappe.throw(_("Account {0} is missing, so the cash settlement cannot be made").format(acc))
    for cc in (DR_CC, CR_CC):
        if not frappe.db.exists("Cost Center", cc):
            frappe.throw(_("Cost centre {0} is missing, so the cash settlement cannot be made").format(cc))
    je = frappe.new_doc(VOUCHER)
    je.update(
        {
            "voucher_type": "Journal Entry",
            "company": doc.company,
            "posting_date": doc.posting_date,
            "user_remark": remark,
        }
    )
    je.append("accounts", {"account": DR_ACCOUNT, "cost_center": DR_CC, "debit_in_account_currency": amount})
    je.append("accounts", {"account": CR_ACCOUNT, "cost_center": CR_CC, "credit_in_account_currency": amount})
    je.flags.ignore_permissions = True
    je.insert()
    je.submit()
    frappe.msgprint(_("Journal Entry {0} created for the cash settlement").format(je.name), alert=True)
