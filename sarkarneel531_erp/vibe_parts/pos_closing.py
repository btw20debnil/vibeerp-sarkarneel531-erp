"""POS Closing Entry: cash denomination count and the difference vs expected cash. The day's cash is not settled here: the
store sends it with Pay Supplier, and the head store receives it with Receive Payment (store_payment.py)."""

import frappe
from frappe import _
from frappe.utils import flt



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
