"""Inter-Store Reconciliation: for Store B and Store C, what moved to Store A, what came back, what Store A settled, and
what the ledger says Store A still owes the store. The Difference column must be 0: the ledger balance of the
Inter-Store Current Account on the store's cost centre equals transferred - returned - settled (from the linked
entries). It also shows what customers still owe Store A for that store's invoices, and the money Store A has collected
for the store but not yet settled."""

import frappe
from frappe import _
from frappe.query_builder.functions import Sum
from frappe.utils import flt

from sarkarneel531_erp.vibe_parts.customer_ledger_store import LEDGER_FOR, LEDGER_STORE
from sarkarneel531_erp.vibe_parts.inter_store import ACCOUNT_NAME, SETTLEMENT, SOURCE


def _company():
    return frappe.defaults.get_user_default("Company") or frappe.db.get_single_value("Global Defaults", "default_company")


def _columns():
    money = {"fieldtype": "Currency", "width": 150}
    return [
        {"label": _("Store"), "fieldname": "store", "fieldtype": "Link", "options": "Warehouse", "width": 140},
        dict(money, label=_("Sales moved to Store A"), fieldname="transferred"),
        dict(money, label=_("Credit notes reversed"), fieldname="returned"),
        dict(money, label=_("Settled by Store A"), fieldname="settled"),
        dict(money, label=_("Store A owes the store (ledger)"), fieldname="due_ledger"),
        dict(money, label=_("Should be (entries)"), fieldname="due_entries"),
        dict(money, label=_("Difference"), fieldname="difference"),
        dict(money, label=_("Customers still owe Store A"), fieldname="customers_owe"),
        dict(money, label=_("Collected by Store A, not settled"), fieldname="held"),
    ]


def execute(filters=None):
    company = _company()
    inter = frappe.db.get_value("Account", {"account_name": ACCOUNT_NAME, "company": company, "is_group": 0}, "name")
    if not inter:
        return _columns(), []
    gl, je, si = frappe.qb.DocType("GL Entry"), frappe.qb.DocType("Journal Entry"), frappe.qb.DocType("Sales Invoice")
    data = []
    for store in sorted(LEDGER_FOR):
        base = (
            frappe.qb.from_(gl)
            .join(je)
            .on((gl.voucher_type == "Journal Entry") & (gl.voucher_no == je.name))
            .where((gl.account == inter) & (gl.cost_center == store) & (gl.is_cancelled == 0))
        )
        moved = base.select(Sum(gl.debit), Sum(gl.credit)).where(je[SOURCE] != "").run()[0]
        paid = base.select(Sum(gl.debit), Sum(gl.credit)).where(je[SETTLEMENT] != "").run()[0]
        ledger = (
            frappe.qb.from_(gl)
            .select(Sum(gl.debit), Sum(gl.credit))
            .where((gl.account == inter) & (gl.cost_center == store) & (gl.is_cancelled == 0))
            .run()[0]
        )
        owe = (
            frappe.qb.from_(si)
            .select(Sum(si.outstanding_amount))
            .where((si.docstatus == 1) & (si.store == store) & (si.cost_center == LEDGER_STORE) & (si.company == company))
            .run()[0][0]
        )
        transferred, returned, settled = flt(moved[0]), flt(moved[1]), flt(paid[1])
        due_ledger = flt(ledger[0]) - flt(ledger[1])
        due_entries = transferred - returned - settled
        data.append(
            {
                "store": store,
                "transferred": transferred,
                "returned": returned,
                "settled": settled,
                "due_ledger": due_ledger,
                "due_entries": due_entries,
                "difference": due_ledger - due_entries,
                "customers_owe": flt(owe),
                "held": due_ledger - flt(owe),
            }
        )
    return _columns(), data
