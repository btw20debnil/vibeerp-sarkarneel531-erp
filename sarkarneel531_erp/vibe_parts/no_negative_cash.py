"""Money cannot go negative: a store cannot pay out more cash / bank money than it has.

Uses ERPNext's own setting: every cash and bank account (not groups) gets "Balance must be" = Debit. ERPNext then refuses,
at submit, any GL posting that leaves the account's total balance below zero (GL Entry on_update -> validate_balance_type;
any document: Payment Entry, Journal Entry, POS / paid invoices). Its words are "Balance for Account X must always be
Debit", so Payment Entry and Journal Entry are checked first here with a clear message: how much is there and how much is
being paid. Store Transaction "Send money" uses the same check (store_transaction.py). Money coming in is never stopped.
An account already below zero is left as it is (the setting is not put on it, so old entries do not block migrate) and is
listed in the log. Safe to run again."""
import frappe
from frappe import _
from frappe.utils import flt, fmt_money

KINDS = ("Cash", "Bank")


def balance(account):
    """The account's balance now (debit - credit, company currency), the same sum ERPNext's own check uses."""
    return flt(frappe.db.sql("select sum(debit) - sum(credit) from `tabGL Entry` where is_cancelled = 0 and account = %s",
                             account)[0][0])


def _money(value, company):
    return fmt_money(value, currency=frappe.get_cached_value("Company", company, "default_currency"))


def check(account, amount, company=None):
    """Throw a clear message when paying `amount` out of a cash / bank account would take it below zero."""
    amount = flt(amount)
    if not account or amount <= 0:
        return
    kind, must_be, acc_company = frappe.db.get_value("Account", account, ["account_type", "balance_must_be", "company"]) or (None, None, None)
    if kind not in KINDS and must_be != "Debit":
        return
    have = balance(account)
    if flt(have - amount, 2) < 0:
        company = company or acc_company
        frappe.throw(_("Not enough money in {0}: balance {1}, paying {2}.").format(
            frappe.bold(account), _money(have, company), _money(amount, company)), title=_("Not enough money"))


def payment_entry(doc, method=None):
    if doc.payment_type in ("Pay", "Internal Transfer"):
        check(doc.paid_from, doc.base_paid_amount or doc.paid_amount, doc.company)


def journal_entry(doc, method=None):
    out = {}
    for row in doc.accounts:
        out[row.account] = out.get(row.account, 0) + flt(row.credit) - flt(row.debit)
    for account, net in out.items():
        if net > 0:
            check(account, net, doc.company)


def account(doc, method=None):
    """New cash / bank accounts get Balance must be = Debit (an existing one only while it is not below zero)."""
    if doc.is_group or doc.account_type not in KINDS or doc.balance_must_be:
        return
    if doc.is_new() or balance(doc.name) >= 0:
        doc.balance_must_be = "Debit"


def setup():
    negative = []
    for a in frappe.get_all("Account", filters={"is_group": 0, "account_type": ["in", list(KINDS)]},
                            fields=["name", "balance_must_be"]):
        if a.balance_must_be == "Debit":
            continue
        bal = balance(a.name)
        if bal < 0:
            negative.append(f"{a.name} ({bal})")
            continue
        frappe.db.set_value("Account", a.name, "balance_must_be", "Debit", update_modified=False)
    if negative:
        msg = "Cash / bank accounts already below zero, left without 'Balance must be Debit': " + ", ".join(negative)
        print(msg)
        frappe.log_error("no_negative_cash", msg)
    frappe.clear_cache(doctype="Account")
