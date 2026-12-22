"""Inter-Store Reconciliation: for each Branch company (RG Panel), what moved to RG Spare, what came back, what RG Spare
settled, and what each side's books say. Each store is a party in the other's books: the store's own company shows
Customer "RG Spare" (due from RG Spare); RG Spare's company shows Supplier "RG Panel" (payable to the store). The two
must be equal, so Difference must be 0. Entries made before the stores were parties sat on the old Current Accounts;
they still count here, and the one-time entry that moved those balances onto the parties is left out of the totals.
It also shows what customers still owe RG Spare for that store's invoices, and the money RG Spare has collected for the
store but not yet settled. The two sides are different companies, so the report reads both."""

import frappe
from frappe import _
from frappe.query_builder.functions import IfNull, Sum
from frappe.utils import flt

from sarkarneel531_erp.vibe_parts.company_stores import branch_companies, head_company, store_of
from sarkarneel531_erp.vibe_parts.inter_store import LEG, MOVE, SETTLEMENT, SOURCE, _account_balance, old_current_account, open_transfers, party_balance, store_party


def _columns():
    money = {"fieldtype": "Currency", "width": 150}
    return [
        {"label": _("Store"), "fieldname": "store", "fieldtype": "Link", "options": "Warehouse", "width": 140},
        dict(money, label=_("Sales moved to RG Spare"), fieldname="transferred"),
        dict(money, label=_("Credit notes reversed"), fieldname="returned"),
        dict(money, label=_("Settled by RG Spare"), fieldname="settled"),
        dict(money, label=_("Due from RG Spare (store's books)"), fieldname="due_store"),
        dict(money, label=_("Payable to store (RG Spare's books)"), fieldname="due_a"),
        dict(money, label=_("Difference"), fieldname="difference"),
        dict(money, label=_("Customers still owe RG Spare"), fieldname="customers_owe"),
        dict(money, label=_("Collected by RG Spare, not settled"), fieldname="held"),
    ]


def execute(filters=None):
    head = head_company()
    if not head:
        return _columns(), []
    from sarkarneel531_erp.vibe_parts.company_stores import user_company

    mine = user_company()
    if mine and mine != head and not {"Accounts Manager", "System Manager"} & set(frappe.get_roles()):
        frappe.throw(_("Only {0} can see the inter-store reconciliation.").format(head), frappe.PermissionError)
    gl, je = frappe.qb.DocType("GL Entry"), frappe.qb.DocType("Journal Entry")
    data = []
    for branch in branch_companies():
        try:
            acc, party_type, party = store_party(branch, head)
            store_party(head, branch)
        except frappe.ValidationError:
            continue
        # the store's side: Customer "RG Spare", plus the old "RG Spare Current Account" for entries made before
        on_party = (gl.account == acc) & (gl.party_type == party_type) & (gl.party == party)
        old_store, old_head = old_current_account(branch, head), old_current_account(head, branch)
        if old_store:
            on_party = on_party | (gl.account == old_store)
        side = (
            frappe.qb.from_(gl)
            .join(je)
            .on((gl.voucher_type == "Journal Entry") & (gl.voucher_no == je.name))
            .where(on_party & (gl.company == branch) & (gl.is_cancelled == 0) & (IfNull(je[LEG], "") != MOVE))
        )
        moved = side.select(Sum(gl.debit), Sum(gl.credit)).where(je[SOURCE] != "").run()[0]
        paid = side.select(Sum(gl.debit), Sum(gl.credit)).where(je[SETTLEMENT] != "").run()[0]
        due_store = party_balance(branch, head) + (_account_balance(old_store) if old_store else 0)
        due_a = -(party_balance(head, branch) + (_account_balance(old_head) if old_head else 0))
        # what customers still owe RG Spare through this store's transfer entries
        sources = set(frappe.get_all("Sales Invoice", filters={"company": branch, "docstatus": 1}, pluck="name"))
        owe = sum(flt(e.open) for e in open_transfers(head) if e.source in sources)
        data.append(
            {
                "store": store_of(branch),
                "transferred": flt(moved[0]),
                "returned": flt(moved[1]),
                "settled": flt(paid[1]),
                "due_store": due_store,
                "due_a": due_a,
                "difference": due_store - due_a,
                "customers_owe": owe,
                "held": due_store - owe,
            }
        )
    return _columns(), data
