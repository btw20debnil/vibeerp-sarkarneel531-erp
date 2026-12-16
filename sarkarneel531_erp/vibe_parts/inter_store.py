"""Inter-store entries: a Store B or Store C credit sale is owed to Store A, and the stores' own books show it.

One company, stores are cost centres. When a Store B / Store C credit invoice (or credit note) is submitted, its customer
dues sit in Store A's ledger (customer_ledger_store.py). This makes the matching linked journal entry by itself:

    selling store (cost centre)   Debit  Inter-Store Current Account   "due from Store A"
    Store A (cost centre)         Credit Inter-Store Current Account   "payable to the selling store"

so the selling store shows the amount as receivable from Store A, not as customer dues, and Store A shows the customer
owing it and the same amount payable to the store until Store A settles it (Inter-Store Settlement). A credit note posts
the reverse. One entry per source invoice: a retry or a second submit makes no second one; cancelling the invoice cancels
its entry. The entry carries the invoice number in "Source invoice" (a plain text field on purpose: a link would stop the
invoice from being cancelled). Only an Accounts Manager or System Manager can cancel such an entry by hand. ERPNext makes
all the postings; nothing is written to the ledgers directly."""

import frappe
from frappe import _
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.query_builder.functions import Sum
from frappe.utils import flt

from sarkarneel531_erp.vibe_parts.customer_ledger_store import LEDGER_STORE, transfer_store

ACCOUNT_NAME = "Inter-Store Current Account"
SOURCE = "custom_source_invoice"
SETTLEMENT = "custom_inter_store_settlement"
ALLOWED = {"Accounts Manager", "System Manager"}
# set while the invoice or settlement itself cancels its own entry
_CANCELLING = {"on": False}


def account(company):
    name = frappe.db.get_value("Account", {"account_name": ACCOUNT_NAME, "company": company, "is_group": 0}, "name")
    if not name:
        frappe.throw(
            _("The account {0} is missing for {1}, so the inter-store entry cannot be made.").format(ACCOUNT_NAME, company),
            title=_("Inter-store account missing"),
        )
    return name


def post(company, posting_date, remark, rows, marks):
    """One balanced journal entry. rows: (account, store, debit, credit); the store is both the cost centre and the Store."""
    entry = frappe.new_doc("Journal Entry")
    entry.update({"voucher_type": "Journal Entry", "company": company, "posting_date": posting_date, "user_remark": remark})
    entry.update(marks)
    has_store = frappe.get_meta("Journal Entry Account").has_field("store")
    for acc, store, debit, credit in rows:
        row = {"account": acc, "cost_center": store, "debit_in_account_currency": debit, "credit_in_account_currency": credit}
        if has_store:
            row["store"] = store
        entry.append("accounts", row)
    entry.flags.ignore_permissions = True  # a system entry made by the invoice or the settlement itself
    entry.insert()
    entry.submit()
    return entry.name


def cancel_linked(field, value):
    """Cancel the submitted journal entries made for this source document."""
    for name in frappe.get_all("Journal Entry", filters={field: value, "docstatus": 1}, pluck="name"):
        entry = frappe.get_doc("Journal Entry", name)
        entry.flags.ignore_permissions = True
        _CANCELLING["on"] = True
        try:
            entry.cancel()
        finally:
            _CANCELLING["on"] = False


def _receivable(doc):
    """What the invoice put on the customer's account: debits less credits on its receivable account."""
    gl = frappe.qb.DocType("GL Entry")
    debit, credit = (
        frappe.qb.from_(gl)
        .select(Sum(gl.debit), Sum(gl.credit))
        .where(
            (gl.voucher_type == "Sales Invoice")
            & (gl.voucher_no == doc.name)
            & (gl.account == doc.debit_to)
            & (gl.is_cancelled == 0)
        )
        .run()[0]
    )
    return flt(debit) - flt(credit)


def on_invoice_submit(doc, method=None):
    store = transfer_store(doc)
    if not store:
        return
    if frappe.db.exists("Journal Entry", {SOURCE: doc.name, "docstatus": 1}):
        return  # one entry per source invoice
    amount = _receivable(doc)
    if not flt(amount):
        return
    inter = account(doc.company)
    if amount > 0:
        rows = [(inter, store, amount, 0), (inter, LEDGER_STORE, 0, amount)]
    else:
        rows = [(inter, store, 0, -amount), (inter, LEDGER_STORE, -amount, 0)]
    remark = _("Inter-store entry for {0} ({1}, customer {2}): the customer owes {3}; {4} is due from it.").format(
        doc.name, store.split(" - ")[0], doc.customer, LEDGER_STORE.split(" - ")[0], store.split(" - ")[0]
    )
    post(doc.company, doc.posting_date, remark, rows, {SOURCE: doc.name})


def on_invoice_cancel(doc, method=None):
    if doc.get("store") and doc.get("cost_center") == LEDGER_STORE:
        cancel_linked(SOURCE, doc.name)


def guard_cancel(doc, method=None):
    """Only authorised users cancel or change an inter-store or settlement entry by hand."""
    if not (doc.get(SOURCE) or doc.get(SETTLEMENT)) or _CANCELLING["on"]:
        return
    if frappe.session.user == "Administrator" or ALLOWED & set(frappe.get_roles()):
        return
    frappe.throw(
        _("This entry belongs to an inter-store transfer. Only an Accounts Manager can cancel it by hand; cancel the invoice instead."),
        title=_("Not allowed"),
    )


def due_from_store(company, store):
    """What the store is owed by Store A: the Inter-Store account's debit less credit on the store's cost centre."""
    gl = frappe.qb.DocType("GL Entry")
    debit, credit = (
        frappe.qb.from_(gl)
        .select(Sum(gl.debit), Sum(gl.credit))
        .where((gl.account == account(company)) & (gl.cost_center == store) & (gl.is_cancelled == 0))
        .run()[0]
    )
    return flt(debit) - flt(credit)


def setup():
    marks = {"no_copy": 1, "read_only": 1, "print_hide": 1, "fieldtype": "Data"}
    create_custom_fields(
        {
            "Journal Entry": [
                dict(marks, fieldname=SOURCE, label="Source invoice", insert_after="user_remark",
                     description="The Store B / Store C invoice this inter-store entry was made for."),
                dict(marks, fieldname=SETTLEMENT, label="Inter-store settlement", insert_after=SOURCE,
                     description="The Inter-Store Settlement this entry was made for."),
            ]
        },
        update=True,
    )
    frappe.clear_cache(doctype="Journal Entry")
