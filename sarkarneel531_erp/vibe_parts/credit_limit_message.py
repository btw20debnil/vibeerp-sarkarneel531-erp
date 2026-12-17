"""Credit limit message that names the limit, what is owed, and which stores it is owed to.

ERPNext already adds up what a customer owes in one company's books (all that company's invoices and entries) and blocks
a bill that takes it over the credit limit, but its message only says "contact your administrator". This check runs just
before a Sales Invoice or Sales Order is submitted, does the same sum with ERPNext's own functions, and when the bill
would go over the limit it stops it with a plain message:
    Test Mobile Shop's credit limit is 5,000. They already owe 1,000 (RG Spare 500, RG Panel 500).
    This bill of 4,500 would take it to 5,500.
RG Panel is its own company but sells on credit that RG Spare collects, so a RG Panel bill is checked against RG Spare's
credit limit and against what the customer owes in RG Spare's books (RG Panel's own sales moved there by the transfer
entries). The store of an open invoice is its Store column, else the store it sold from, else its cost centre.
Cash (POS) bills and returns are not checked. If the sum comes out under the limit, ERPNext's own check still runs
after this and stays as the backstop. Nothing is written."""

import frappe
from frappe import _
from frappe.utils import flt

from sarkarneel531_erp.vibe_parts.company_stores import head_company, is_branch, store_name
from sarkarneel531_erp.vibe_parts.inter_store import open_transfers


def _money(value):
    return frappe.format_value(flt(value), {"fieldtype": "Currency"})


def _owed_by_store(company, customer):
    rows = frappe.db.sql(
        """select coalesce(nullif(store, ''), nullif(set_warehouse, ''), cost_center) as store,
                  sum(outstanding_amount) as owed
           from `tabSales Invoice`
           where customer = %s and company = %s and docstatus = 1 and is_return = 0 and outstanding_amount > 0
           group by 1 order by 1""",
        (customer, company),
        as_dict=True,
    )
    return [(r.store or _("no store"), flt(r.owed)) for r in rows]


def _owed_via_transfers(company, customer):
    """What the customer owes RG Spare on transfer entries, by the store whose sale it was."""
    by_store = {}
    for entry in open_transfers(company, customer):
        seller = frappe.db.get_value("Sales Invoice", entry.source, "company")
        label = store_name(seller) if seller else _("no store")
        by_store[label] = by_store.get(label, 0) + flt(entry.open)
    return sorted(by_store.items())


def check(doc, method=None):
    if doc.get("is_pos") or doc.get("is_return") or not doc.get("customer") or flt(doc.grand_total) <= 0:
        return
    from erpnext.selling.doctype.customer.customer import get_credit_limit, get_customer_outstanding

    head = head_company()
    limit_company = head if is_branch(doc.company) else doc.company
    limit = flt(get_credit_limit(doc.customer, limit_company))
    if limit <= 0:
        return
    # an invoice replaces its unbilled orders, so they are only counted when the bill itself is an order
    ignore_orders = doc.doctype == "Sales Invoice"
    # (ERPNext's figure comes from the customer's ledger, so the transfer entries are already in it)
    owed = flt(get_customer_outstanding(doc.customer, limit_company, ignore_outstanding_sales_order=ignore_orders))
    if limit_company != doc.company:
        owed += flt(get_customer_outstanding(doc.customer, doc.company, ignore_outstanding_sales_order=ignore_orders))
    after = owed + flt(doc.grand_total)
    if after <= limit:
        return
    parts = _owed_by_store(limit_company, doc.customer) + (_owed_via_transfers(head, doc.customer) if head else [])
    stores = ", ".join(f"{s.split(' - ')[0]} {_money(v)}" for s, v in parts)
    lines = [
        _("{0}'s credit limit is {1}.").format(doc.customer, _money(limit)),
        _("They already owe {0}{1}.").format(_money(owed), f" ({stores})" if stores else ""),
        _("This bill of {0} would take it to {1}.").format(_money(doc.grand_total), _money(after)),
    ]
    frappe.throw("<br>".join(lines), title=_("Credit limit crossed"))
