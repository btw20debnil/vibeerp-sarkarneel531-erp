"""Inter-store entries: a Store B or Store C credit sale is moved to Store A by two linked entries, Tally style.

One company, stores are cost centres. A Store B / Store C credit invoice is booked in the selling store's books first
(Customer debit, Sales credit). When it is submitted, two journal entries are made by themselves:

    entry in the selling store    Debit  "Store A Current Account"   Credit  Customer      (the store now has "due from Store A")
    entry in Store A              Debit  Customer                    Credit  "Store C Current Account" (or Store B)

so the selling store shows no customer dues, only the amount due from Store A, and Store A shows the customer owing it and
the same amount payable to the store until Store A settles it (Inter-Store Settlement). Both customer rows name the
invoice, so the invoice stays open (its balance is not changed) and Store A's receipt still clears it. A credit note posts
the reverse, naming the invoice it returns. One pair per source invoice: a retry or a second submit makes no second one;
cancelling the invoice cancels both entries. The entries carry the invoice number in "Source invoice" and "Transfer
entry" says which side it is. Only an Accounts Manager or System Manager can cancel such an entry by hand. ERPNext makes
all the postings; nothing is written to the ledgers directly. The three accounts (Store A / B / C Current Account) are
ordinary accounts of the company, made as data."""

import frappe
from frappe import _
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.query_builder.functions import Sum
from frappe.utils import flt

from sarkarneel531_erp.vibe_parts.customer_ledger_store import LEDGER_STORE, _short, transfer_store

SOURCE = "custom_source_invoice"
SETTLEMENT = "custom_inter_store_settlement"
LEG = "custom_transfer_leg"
STORE_SIDE, LEDGER_SIDE = "Selling store", "Store A"
ALLOWED = {"Accounts Manager", "System Manager"}
# set while the invoice or settlement itself cancels its own entries
_CANCELLING = {"on": False}


def current_account(company, store):
    """The store's Current Account (named "Store C Current Account - RGS" for Store C)."""
    account_name = f"{_short(store)} Current Account"
    name = frappe.db.get_value("Account", {"account_name": account_name, "company": company, "is_group": 0}, "name")
    if not name:
        frappe.throw(
            _("The account {0} is missing for {1}, so the inter-store entry cannot be made.").format(account_name, company),
            title=_("Inter-store account missing"),
        )
    return name


def post(company, posting_date, remark, rows, marks):
    """One balanced journal entry. rows: (account, store, debit, credit[, extra row values]); the store is both the cost
    centre and the Store."""
    entry = frappe.new_doc("Journal Entry")
    entry.update({"voucher_type": "Journal Entry", "company": company, "posting_date": posting_date, "user_remark": remark})
    entry.update(marks)
    has_store = frappe.get_meta("Journal Entry Account").has_field("store")
    for acc, store, debit, credit, *extra in rows:
        row = {"account": acc, "cost_center": store, "debit_in_account_currency": debit, "credit_in_account_currency": credit}
        if has_store:
            row["store"] = store
        if extra:
            row.update(extra[0])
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
    if doc.get("is_return") and not frappe.db.exists("Journal Entry", {SOURCE: doc.return_against, "docstatus": 1}):
        return  # the sale it returns was never moved to Store A
    amount = _receivable(doc)
    if not flt(amount):
        return
    amt, forward = abs(amount), amount > 0

    def debit(account, where, extra=None):
        return (account, where, amt, 0, extra or {}) if forward else (account, where, 0, amt, extra or {})

    def credit(account, where, extra=None):
        return (account, where, 0, amt, extra or {}) if forward else (account, where, amt, 0, extra or {})

    # a credit note names the invoice it returns: ERPNext keeps the open amount on that invoice
    named = doc.return_against if doc.get("is_return") else doc.name
    customer = {"party_type": "Customer", "party": doc.customer, "reference_type": "Sales Invoice", "reference_name": named}
    store_a, store_x, debtors = current_account(doc.company, LEDGER_STORE), current_account(doc.company, store), doc.debit_to
    short_store, short_a = _short(store), _short(LEDGER_STORE)
    entries = {
        STORE_SIDE: (
            _("Transfer entry in {0} for {1} (customer {2}): {3} now owes the amount, {0} is due from {3}.").format(
                short_store, doc.name, doc.customer, short_a
            ),
            [debit(store_a, store), credit(debtors, store, customer)],
        ),
        LEDGER_SIDE: (
            _("Matching entry in {3} for {1} (customer {2}): the customer owes {3}, which owes {0}.").format(
                short_store, doc.name, doc.customer, short_a
            ),
            [debit(debtors, LEDGER_STORE, customer), credit(store_x, LEDGER_STORE)],
        ),
    }
    for leg, (remark, rows) in entries.items():
        if frappe.db.exists("Journal Entry", {SOURCE: doc.name, LEG: leg, "docstatus": 1}):
            continue  # one entry per side per source invoice
        post(doc.company, doc.posting_date, remark, rows, {SOURCE: doc.name, LEG: leg})


def on_invoice_cancel(doc, method=None):
    if frappe.db.exists("Journal Entry", {SOURCE: doc.name, "docstatus": 1}):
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
    """What the store is owed by Store A: its Store A Current Account, debit less credit, on the store's own cost centre."""
    gl = frappe.qb.DocType("GL Entry")
    debit, credit = (
        frappe.qb.from_(gl)
        .select(Sum(gl.debit), Sum(gl.credit))
        .where((gl.account == current_account(company, LEDGER_STORE)) & (gl.cost_center == store) & (gl.is_cancelled == 0))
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
                dict(marks, fieldname=LEG, label="Transfer entry", insert_after=SOURCE,
                     description="Which side of the transfer this entry is: in the selling store, or in Store A."),
                dict(marks, fieldname=SETTLEMENT, label="Inter-store settlement", insert_after=LEG,
                     description="The Inter-Store Settlement this entry was made for."),
            ]
        },
        update=True,
    )
    frappe.clear_cache(doctype="Journal Entry")
