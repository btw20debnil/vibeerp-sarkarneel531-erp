"""Inter-Store Settlement: Store A pays a store (today Store C) what it owes it for that store's credit sales.

A Store C credit sale is owed by the customer to Store A, and Store A owes the same amount to the selling
store until it settles (inter_store.py). Submitting this form pays it out with one linked journal entry:
    Store A's books:       Debit "Store C Current Account", Credit Store A's cash (or the account chosen)
    selling store's books: Debit the store's cash (or the account chosen), Credit "Store A Current Account"
The amount can never be more than Store A owes that store. Cancelling the form cancels its entry. Only an Accounts
Manager or System Manager can make or cancel it. ERPNext does the posting."""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from sarkarneel531_erp.vibe_parts.customer_ledger_store import LEDGER_FOR, LEDGER_STORE
from sarkarneel531_erp.vibe_parts.inter_store import SETTLEMENT, cancel_linked, current_account, due_from_store, post


def _cash(company, store):
    abbr = frappe.get_cached_value("Company", company, "abbr")
    name = f"Cash - {store.split(' - ')[0]} - {abbr}"
    return name if frappe.db.exists("Account", name) else None


class InterStoreSettlement(Document):
    def validate(self):
        self.company = self.company or frappe.defaults.get_user_default("Company") or frappe.db.get_single_value("Global Defaults", "default_company")
        if self.store not in LEDGER_FOR:
            frappe.throw(_("Choose Store C: it is the store Store A owes."), title=_("Which store?"))
        self.paid_from_account = self.paid_from_account or _cash(self.company, LEDGER_STORE)
        self.paid_to_account = self.paid_to_account or _cash(self.company, self.store)
        if not self.paid_from_account or not self.paid_to_account:
            frappe.throw(_("Choose the accounts the money goes out of and into."), title=_("Accounts missing"))
        due = due_from_store(self.company, self.store)
        self.due_now = due
        money = {"fieldtype": "Currency"}
        if flt(self.amount) <= 0:
            frappe.throw(_("Type the amount paid."))
        if flt(self.amount) > due:
            frappe.throw(
                _("Store A owes {0} {1}. You typed {2}. Enter {1} or less.").format(
                    self.store.split(" - ")[0], frappe.format_value(due, money), frappe.format_value(self.amount, money)
                ),
                title=_("More than is owed"),
            )

    def on_submit(self):
        amount = flt(self.amount)
        remark = _("Settlement {0}: Store A pays {1}. {2}").format(self.name, self.store.split(" - ")[0], self.remarks or "")
        rows = [
            (current_account(self.company, self.store), LEDGER_STORE, amount, 0),
            (self.paid_from_account, LEDGER_STORE, 0, amount),
            (self.paid_to_account, self.store, amount, 0),
            (current_account(self.company, LEDGER_STORE), self.store, 0, amount),
        ]
        self.db_set("journal_entry", post(self.company, self.posting_date, remark.strip(), rows, {SETTLEMENT: self.name}))

    def on_cancel(self):
        cancel_linked(SETTLEMENT, self.name)
