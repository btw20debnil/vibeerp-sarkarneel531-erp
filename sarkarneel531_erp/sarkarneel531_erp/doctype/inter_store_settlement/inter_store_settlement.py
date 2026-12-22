"""Inter-Store Settlement: RG Spare pays a store (today RG Panel, its own company) what it owes it for that store's credit sales.

A RG Panel credit sale is owed by the customer to RG Spare, and RG Spare owes the same amount to the selling
store until it settles (inter_store.py). Each store is a party in the other's books: RG Panel is a Supplier in RG Spare's,
RG Spare is a Customer in RG Panel's. Submitting this form pays it out with one linked journal entry in each company:
    entry in RG Spare's company:  Debit Supplier "RG Panel" (Creditors), Credit RG Spare's cash (or the account chosen)
    entry in RG Panel's company:  Debit the store's cash (or the account chosen), Credit Customer "RG Spare" (Debtors)
The amount can never be more than RG Spare owes that store. Cancelling the form cancels both entries. Only an Accounts
Manager or System Manager can make or cancel it. ERPNext does the posting."""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from sarkarneel531_erp.vibe_parts.company_stores import company_of_store, head_company, is_branch, store_name, store_of
from sarkarneel531_erp.vibe_parts.inter_store import SETTLEMENT, cancel_linked, due_from_store, post, store_party


def _cash(company):
    return frappe.get_cached_value("Company", company, "default_cash_account")


class InterStoreSettlement(Document):
    def validate(self):
        head = head_company()
        if not head:
            frappe.throw(_("No company is set as the head store."), title=_("Which store?"))
        self.company = head  # RG Spare pays, in its own books
        branch = company_of_store(self.store)
        if not is_branch(branch) or store_of(branch) != self.store:
            frappe.throw(_("Choose RG Panel: it is the store RG Spare owes."), title=_("Which store?"))
        self.paid_from_account = self.paid_from_account or _cash(head)
        self.paid_to_account = self.paid_to_account or _cash(branch)
        if not self.paid_from_account or not self.paid_to_account:
            frappe.throw(_("Choose the accounts the money goes out of and into."), title=_("Accounts missing"))
        if frappe.db.get_value("Account", self.paid_from_account, "company") != head:
            frappe.throw(_("The paying account must belong to {0}.").format(head))
        if frappe.db.get_value("Account", self.paid_to_account, "company") != branch:
            frappe.throw(_("The receiving account must belong to {0}.").format(branch))
        due = due_from_store(branch)
        self.due_now = due
        money = {"fieldtype": "Currency"}
        if flt(self.amount) <= 0:
            frappe.throw(_("Type the amount paid."))
        if flt(self.amount) > due:
            frappe.throw(
                _("RG Spare owes {0} {1}. You typed {2}. Enter {1} or less.").format(
                    store_name(branch), frappe.format_value(due, money), frappe.format_value(self.amount, money)
                ),
                title=_("More than is owed"),
            )

    def on_submit(self):
        head, branch = self.company, company_of_store(self.store)
        amount = flt(self.amount)
        remark = _("Settlement {0}: RG Spare pays {1}. {2}").format(self.name, store_name(branch), self.remarks or "").strip()
        marks = {SETTLEMENT: self.name}
        head_acc, head_pt, head_p = store_party(head, branch)
        branch_acc, branch_pt, branch_p = store_party(branch, head)
        # one entry in each company's books; cancelled together with this form
        post(head, self.posting_date, remark, [
            (head_acc, store_of(head), amount, 0, {"party_type": head_pt, "party": head_p}),
            (self.paid_from_account, store_of(head), 0, amount),
        ], marks)
        entry = post(branch, self.posting_date, remark, [
            (self.paid_to_account, self.store, amount, 0),
            (branch_acc, self.store, 0, amount, {"party_type": branch_pt, "party": branch_p}),
        ], marks)
        self.db_set("journal_entry", entry)

    def on_cancel(self):
        cancel_linked(SETTLEMENT, self.name)
