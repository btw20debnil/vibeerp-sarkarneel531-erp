"""Supplier Payment: the one small form a store person uses to pay a supplier (supplier name + amount).
Submitting it makes and submits an ordinary payment record through ERPNext's own Payment Entry, which clears the
supplier's oldest invoices first (vibe_parts/payment_fifo.py). Cancelling it cancels that payment record.
A store user's payment counts and clears only their own store's invoices; the owner's counts all of them.
The amount can never be more than the supplier is owed (the open invoices): a typing mistake is refused with the
amount due. ERPNext does all the posting. Nothing is written to the ledgers directly."""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from sarkarneel531_erp.vibe_parts.credit_sale_store import user_store

PAYMENT = "Payment Entry"


def _company():
    return frappe.defaults.get_user_default("Company") or frappe.db.get_single_value("Global Defaults", "default_company")


def _owed(company, supplier, store=None):
    """What the supplier is owed: the open amount of their submitted invoices (this store's only, for a store user)."""
    filters = {"supplier": supplier, "company": company, "docstatus": 1, "is_return": 0, "outstanding_amount": [">", 0]}
    if store:
        filters["cost_center"] = store
    rows = frappe.get_all("Purchase Invoice", filters=filters, pluck="outstanding_amount")
    return flt(sum(rows))


def _mode_and_account(company, mode, store):
    if not mode:
        short = store.split(" - ")[0] if store else ""
        mode = f"Cash {short}" if short and frappe.db.exists("Mode of Payment", f"Cash {short}") else "Cash"
    account = frappe.db.get_value("Mode of Payment Account", {"parent": mode, "company": company}, "default_account")
    return mode, account or frappe.get_cached_value("Company", company, "default_cash_account")


class SupplierPayment(Document):
    def validate(self):
        if flt(self.amount) <= 0:
            frappe.throw(_("Type the amount paid."))
        company = _company()
        owed = _owed(company, self.supplier, user_store(company))
        money = {"fieldtype": "Currency"}
        if owed <= 0:
            frappe.throw(
                _("Nothing is due to {0}: they have no open invoice.").format(self.supplier),
                title=_("Nothing to pay"),
            )
        if flt(self.amount) > owed:
            frappe.throw(
                _("The amount due to {0} is {1}. You typed {2}. Enter {1} or less.").format(
                    self.supplier, frappe.format_value(owed, money), frappe.format_value(self.amount, money)
                ),
                title=_("More than is due"),
            )

    def on_submit(self):
        company = _company()
        store = user_store(company)
        mode, account = _mode_and_account(company, self.mode_of_payment, store)
        if not account:
            frappe.throw(_("No cash account is set for {0}.").format(mode))
        pe = frappe.new_doc(PAYMENT)
        pe.payment_type = "Pay"
        pe.company = company
        pe.posting_date = self.payment_date
        pe.party_type = "Supplier"
        pe.party = self.supplier
        pe.mode_of_payment = mode
        pe.paid_from = account
        pe.paid_amount = self.amount
        pe.received_amount = self.amount
        if store:
            pe.cost_center = store
        pe.remarks = _("Paid through Supplier Payment {0}").format(self.name)
        pe.insert(ignore_permissions=True)
        money = {"fieldtype": "Currency"}
        lines = [f"{r.reference_name}: {frappe.format_value(r.allocated_amount, money)}" for r in pe.references]
        if flt(pe.unallocated_amount) > 0:
            lines.append(_("Not against any invoice (kept as advance): {0}").format(frappe.format_value(pe.unallocated_amount, money)))
        pe.submit()
        self.db_set({"payment_entry": pe.name, "result": "\n".join(lines) or _("No open invoices: the whole amount is kept as advance.")})

    def on_cancel(self):
        if self.payment_entry and frappe.db.get_value(PAYMENT, self.payment_entry, "docstatus") == 1:
            frappe.get_doc(PAYMENT, self.payment_entry).cancel()
