"""Credit limit message that names the limit, what is owed, and which stores it is owed to.

ERPNext already adds up what a customer owes across every store (one company, one customer ledger) and blocks a bill
that takes it over the one credit limit, but its message only says "contact your administrator". This check runs just
before a Sales Invoice or Sales Order is submitted, does the same sum with ERPNext's own functions, and when the bill
would go over the limit it stops it with a plain message:
    Test Mobile Shop's credit limit is 5,000. They already owe 1,000 (Store A 500, Store C 500).
    This bill of 4,500 would take it to 5,500.
The store of an open invoice is its Store column, else the store it sold from, else its cost centre.
Cash (POS) bills and returns are not checked. If the sum comes out under the limit, ERPNext's own check still runs
after this and stays as the backstop. Nothing is written."""

import frappe
from frappe import _
from frappe.utils import flt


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


def check(doc, method=None):
    if doc.get("is_pos") or doc.get("is_return") or not doc.get("customer") or flt(doc.grand_total) <= 0:
        return
    from erpnext.selling.doctype.customer.customer import get_credit_limit, get_customer_outstanding

    limit = flt(get_credit_limit(doc.customer, doc.company))
    if limit <= 0:
        return
    # an invoice replaces its unbilled orders, so they are only counted when the bill itself is an order
    owed = flt(get_customer_outstanding(doc.customer, doc.company, ignore_outstanding_sales_order=doc.doctype == "Sales Invoice"))
    after = owed + flt(doc.grand_total)
    if after <= limit:
        return
    stores = ", ".join(f"{s.split(' - ')[0]} {_money(v)}" for s, v in _owed_by_store(doc.company, doc.customer))
    lines = [
        _("{0}'s credit limit is {1}.").format(doc.customer, _money(limit)),
        _("They already owe {0}{1}.").format(_money(owed), f" ({stores})" if stores else ""),
        _("This bill of {0} would take it to {1}.").format(_money(doc.grand_total), _money(after)),
    ]
    frappe.throw("<br>".join(lines), title=_("Credit limit crossed"))
