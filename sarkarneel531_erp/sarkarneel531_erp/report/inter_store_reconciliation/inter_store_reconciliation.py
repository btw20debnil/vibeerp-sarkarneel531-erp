"""Inter-Store Reconciliation: for Store B and Store C, what moved to Store A, what came back, what Store A settled,
and what each side's books say. The store's books show "Store A Current Account" (due from Store A); Store A's books show
"Store C Current Account" (or B) (payable to the store). The two must be equal, so Difference must be 0. It also shows
what customers still owe Store A for that store's invoices, and the money Store A has collected for the store but not
yet settled."""

import frappe
from frappe import _
from frappe.query_builder.functions import Sum
from frappe.utils import flt

from sarkarneel531_erp.vibe_parts.customer_ledger_store import LEDGER_FOR, LEDGER_STORE
from sarkarneel531_erp.vibe_parts.inter_store import SETTLEMENT, SOURCE


def _company():
    return frappe.defaults.get_user_default("Company") or frappe.db.get_single_value("Global Defaults", "default_company")


def _columns():
    money = {"fieldtype": "Currency", "width": 150}
    return [
        {"label": _("Store"), "fieldname": "store", "fieldtype": "Link", "options": "Warehouse", "width": 140},
        dict(money, label=_("Sales moved to Store A"), fieldname="transferred"),
        dict(money, label=_("Credit notes reversed"), fieldname="returned"),
        dict(money, label=_("Settled by Store A"), fieldname="settled"),
        dict(money, label=_("Due from Store A (store's books)"), fieldname="due_store"),
        dict(money, label=_("Payable to store (Store A's books)"), fieldname="due_a"),
        dict(money, label=_("Difference"), fieldname="difference"),
        dict(money, label=_("Customers still owe Store A"), fieldname="customers_owe"),
        dict(money, label=_("Collected by Store A, not settled"), fieldname="held"),
    ]


def _account(company, store):
    return frappe.db.get_value(
        "Account", {"account_name": f"{store.split(' - ')[0]} Current Account", "company": company, "is_group": 0}, "name"
    )


def execute(filters=None):
    company = _company()
    store_a = _account(company, LEDGER_STORE)
    if not store_a:
        return _columns(), []
    gl, je, si = frappe.qb.DocType("GL Entry"), frappe.qb.DocType("Journal Entry"), frappe.qb.DocType("Sales Invoice")
    data = []
    for store in sorted(LEDGER_FOR):
        store_x = _account(company, store)
        if not store_x:
            continue
        in_store = (
            frappe.qb.from_(gl)
            .join(je)
            .on((gl.voucher_type == "Journal Entry") & (gl.voucher_no == je.name))
            .where((gl.account == store_a) & (gl.cost_center == store) & (gl.is_cancelled == 0))
        )
        moved = in_store.select(Sum(gl.debit), Sum(gl.credit)).where(je[SOURCE] != "").run()[0]
        paid = in_store.select(Sum(gl.debit), Sum(gl.credit)).where(je[SETTLEMENT] != "").run()[0]
        mine = (
            frappe.qb.from_(gl)
            .select(Sum(gl.debit), Sum(gl.credit))
            .where((gl.account == store_a) & (gl.cost_center == store) & (gl.is_cancelled == 0))
            .run()[0]
        )
        theirs = (
            frappe.qb.from_(gl)
            .select(Sum(gl.debit), Sum(gl.credit))
            .where((gl.account == store_x) & (gl.cost_center == LEDGER_STORE) & (gl.is_cancelled == 0))
            .run()[0]
        )
        owe = (
            frappe.qb.from_(si)
            .select(Sum(si.outstanding_amount))
            .where((si.docstatus == 1) & (si.store == store) & (si.cost_center == store) & (si.company == company))
            .run()[0][0]
        )
        due_store = flt(mine[0]) - flt(mine[1])
        due_a = flt(theirs[1]) - flt(theirs[0])
        data.append(
            {
                "store": store,
                "transferred": flt(moved[0]),
                "returned": flt(moved[1]),
                "settled": flt(paid[1]),
                "due_store": due_store,
                "due_a": due_a,
                "difference": due_store - due_a,
                "customers_owe": flt(owe),
                "held": due_store - flt(owe),
            }
        )
    return _columns(), data
