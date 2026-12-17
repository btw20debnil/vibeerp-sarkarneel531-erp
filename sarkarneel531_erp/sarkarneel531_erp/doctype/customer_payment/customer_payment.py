"""Customer Payment: the one small form for money a customer pays (customer name + amount), entered at RG Spare
(always in RG Spare's company).
Submitting it makes and submits an ordinary payment record through ERPNext's own Payment Entry, which clears the
customer's oldest sales invoices first (vibe_parts/payment_fifo.py), RG Spare and RG Panel sales together, with no
picking by hand. The cash goes into RG Spare's cash. Cancelling it cancels that payment record.
When another store (RG Panel) sends the cash to RG Spare, "Cash sent by store" names it: RG Spare's ledger entry for
that customer says so in its remark ("Cash sent by RG Panel", the payment record is marked as having its own remark,
otherwise ERPNext writes its own wording over it) and in the ledger's Store column.
The amount can never be more than the customer owes: a typing mistake is refused with the amount due.
A store login of another store cannot enter it. Paying for the customer named like a store ("RG Shop-1") is how RG Spare
records the cash RG Shop-1 hands over. ERPNext does all the posting. Nothing is written to the ledgers directly."""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from sarkarneel531_erp.vibe_parts.company_stores import head_company, store_name
from sarkarneel531_erp.vibe_parts.customer_ledger_store import ledger_for, ledger_store
from sarkarneel531_erp.vibe_parts.inter_store import open_transfers

PAYMENT = "Payment Entry"


def _company():
    """Customer payments are always entered in the head company (RG Spare's books)."""
    head = head_company()
    if not head:
        frappe.throw(_("No company is set as the head store."), title=_("Which store?"))
    return head


def _owed(company, customer):
    """What the customer owes in RG Spare's books: the open amount of their sales invoices plus of the transfer entries
    that moved RG Panel's credit sales to RG Spare."""
    rows = frappe.get_all(
        "Sales Invoice",
        filters={"customer": customer, "company": company, "docstatus": 1, "is_return": 0, "outstanding_amount": [">", 0]},
        pluck="outstanding_amount",
    )
    return flt(sum(rows)) + flt(sum(e.open for e in open_transfers(company, customer)))


def _mode_and_account(company, mode):
    if not mode:
        short = store_name(head_company())
        mode = f"Cash {short}" if frappe.db.exists("Mode of Payment", f"Cash {short}") else "Cash"
    account = frappe.db.get_value("Mode of Payment Account", {"parent": mode, "company": company}, "default_account")
    return mode, account or frappe.get_cached_value("Company", company, "default_cash_account")


from sarkarneel531_erp.vibe_parts.company_stores import user_company


class CustomerPayment(Document):
    def validate(self):
        company = _company()
        mine = user_company()
        if mine and mine != company and not self.flags.from_store_payment:
            frappe.throw(
                _("Customer payments are entered at {0}.").format(store_name(company)),
                title=_("Not your store"),
            )
        if self.from_store and self.from_store not in ledger_for():
            frappe.throw(_("Cash sent by store must be another store, like RG Panel."))
        if flt(self.amount) <= 0:
            frappe.throw(_("Type the amount received."))
        owed = _owed(company, self.customer)
        money = {"fieldtype": "Currency"}
        if owed <= 0:
            frappe.throw(
                _("{0} owes nothing: there is no open invoice.").format(self.customer),
                title=_("Nothing to receive"),
            )
        if flt(self.amount) > owed:
            frappe.throw(
                _("{0} owes {1}. You typed {2}. Enter {1} or less.").format(
                    self.customer, frappe.format_value(owed, money), frappe.format_value(self.amount, money)
                ),
                title=_("More than is owed"),
            )

    def on_submit(self):
        from erpnext.accounts.party import get_party_account

        company = _company()
        mode, account = _mode_and_account(company, self.mode_of_payment)
        if not account:
            frappe.throw(_("No cash account is set for {0}.").format(mode))
        pe = frappe.new_doc(PAYMENT)
        pe.payment_type = "Receive"
        pe.company = company
        pe.posting_date = self.payment_date
        pe.party_type = "Customer"
        pe.party = self.customer
        pe.mode_of_payment = mode
        pe.paid_from = get_party_account("Customer", self.customer, company)
        pe.paid_to = account
        pe.paid_amount = self.amount
        pe.received_amount = self.amount
        pe.cost_center = ledger_store()
        if self.from_store:
            pe.custom_remarks = 1
            pe.remarks = _("Cash sent by {0}. Received through Customer Payment {1}").format(self.from_store.split(" - ")[0], self.name)
            if pe.meta.has_field("store"):
                pe.store = self.from_store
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
