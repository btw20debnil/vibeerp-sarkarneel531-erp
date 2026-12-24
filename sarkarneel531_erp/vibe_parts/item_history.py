"""What an item was sold for before, for the side panel on the Sales Order and Sales Invoice screens.

For each item asked for: its last purchases from any supplier, the last sales to this customer, and the last sales to
other customers. Counts the company's Purchase and Sales Invoices, drafts too and marked as such (cancelled ones, returns
and free items left out). A login sees only the invoices it could open from its own lists, because the rows show names and
rates; the purchases also need the right to see buying prices (cost_guard)."""

import frappe
from frappe.desk.reportview import build_match_conditions

from sarkarneel531_erp.vibe_parts.cost_guard import sees_costs

ROWS = 5
OTHERS = 20  # sales to other customers
MAX_ITEMS = 60
POPULAR = 1000  # an item with more lines than this is looked up from the newest invoices back
RECENT = 1500  # how many invoices back that goes before reading all the item's lines instead

INV = "`tabSales Invoice`"
FIELDS = f"l.item_code, l.qty, l.uom, l.rate, {INV}.name, {INV}.docstatus, {INV}.posting_date, {INV}.customer_name"
NEWEST = f"{INV}.posting_date desc, {INV}.posting_time desc, {INV}.creation desc, l.idx"

PINV = "`tabPurchase Invoice`"
PFIELDS = f"l.item_code, l.qty, l.uom, l.rate, {PINV}.name, {PINV}.docstatus, {PINV}.posting_date, {PINV}.supplier_name"
PNEWEST = f"{PINV}.posting_date desc, {PINV}.posting_time desc, {PINV}.creation desc, l.idx"


@frappe.whitelist(methods=["POST"])
def history(company: str, customer: str | None = None, items: str | list | None = None, exclude: str | None = None):
    frappe.has_permission("Sales Invoice", "read", throw=True)
    codes = list(dict.fromkeys(i for i in (frappe.parse_json(items or "[]") or []) if i and isinstance(i, str)))
    if len(codes) > MAX_ITEMS:
        frappe.throw(f"Ask for at most {MAX_ITEMS} items at a time")
    out = {code: {"mine": [], "others": []} for code in codes}
    if not company or not codes:
        return out

    # the same rules as the Sales Invoice list; its % signs come back already doubled
    allowed = build_match_conditions("Sales Invoice")
    where = f"""l.parenttype = 'Sales Invoice' and l.is_free_item = 0 and {INV}.company = %(company)s
        and {INV}.docstatus < 2 and {INV}.is_return = 0 and {INV}.name != %(exclude)s"""
    if allowed:
        where += f" and ({allowed})"
    args = {"company": company, "customer": customer or "", "exclude": exclude or ""}

    rest = []
    popular = _popular(codes)
    for code in codes:
        found = _from_newest(code, where, args) if code in popular else None
        if found:
            _fill(out[code], *found)
        else:
            rest.append(code)
    if rest:
        by_code = {code.casefold(): code for code in rest}
        for r in _from_lines(rest, where, args):
            code = r.item_code if r.item_code in out else by_code.get(r.item_code.casefold())
            if code:
                _fill(out[code], *(([r], []) if customer and r.mine else ([], [r])))
    if frappe.has_permission("Purchase Invoice", "read") and sees_costs():
        _add_bought(out, company)
    return out


def _add_bought(out, company):
    """The last purchases of each item, from any supplier: out[item]["bought"]."""
    allowed = build_match_conditions("Purchase Invoice")
    where = f"""l.parenttype = 'Purchase Invoice' and l.is_free_item = 0 and {PINV}.company = %(company)s
        and {PINV}.docstatus < 2 and {PINV}.is_return = 0"""
    if allowed:
        where += f" and ({allowed})"
    codes = list(out)
    by_code = {code.casefold(): code for code in codes}
    for code in codes:
        out[code]["bought"] = []
    popular = _popular(codes, "Purchase Invoice Item")
    rest = [code for code in codes if code not in popular]
    rows = _bought_lines(rest, where, company) if rest else []
    for code in codes:
        if code in popular:
            rows += _bought_newest(code, where, company) or _bought_lines([code], where, company)
    for r in rows:
        code = r.item_code if r.item_code in out else by_code.get(r.item_code.casefold())
        if code:
            out[code]["bought"].append({**_row(r), "supplier": r.supplier_name})


def _bought_lines(codes, where, company):
    return frappe.db.sql(
        f"""select {PFIELDS}
            from (
                select l.name as line, l.parent as invoice, row_number() over (partition by l.item_code order by {PNEWEST}) as place
                from `tabPurchase Invoice Item` l force index (item_code)
                straight_join {PINV} on {PINV}.name = l.parent
                where l.item_code in %(items)s and {where}
            ) r
            join `tabPurchase Invoice Item` l on l.name = r.line
            join {PINV} on {PINV}.name = r.invoice
            where r.place <= {ROWS}
            order by r.place""",
        {"company": company, "items": codes},
        as_dict=True,
    )


def _bought_newest(code, where, company):
    """For an item bought very often: read from the newest bills back; None when the recent ones are not enough."""
    since = frappe.db.sql(f"select posting_date from {PINV} order by posting_date desc limit 1 offset {RECENT}")

    def read(fields, order, since):
        return frappe.db.sql(
            f"""select {fields} from {PINV} force index (posting_date)
                straight_join `tabPurchase Invoice Item` l force index (parent) on l.parent = {PINV}.name
                where l.item_code = %(item)s and {PINV}.posting_date >= %(since)s and {where}
                order by {order} limit {ROWS}""",
            {"company": company, "item": code, "since": since},
            as_dict=True,
        )

    dates = read(f"{PINV}.posting_date", f"{PINV}.posting_date desc", since[0][0] if since else "1900-01-01")
    return read(PFIELDS, PNEWEST, dates[-1].posting_date) if len(dates) == ROWS else None


def _fill(entry, mine, others):
    for r in mine:
        entry["mine"].append(_row(r))
    for r in others:
        entry["others"].append({**_row(r), "customer": r.customer_name})


def _row(r):
    return {"date": str(r.posting_date), "qty": r.qty, "uom": r.uom, "rate": r.rate, "name": r.name, "draft": int(r.docstatus == 0)}


def _popular(codes, lines="Sales Invoice Item"):
    """The items with more than POPULAR lines (stops counting there)."""
    one = f"(select %s as code from `tab{lines}` where item_code = %s limit 1 offset {POPULAR})"
    values = [v for code in codes for v in (code, code)]
    return {r[0] for r in frappe.db.sql(" union all ".join([one] * len(codes)), values)}


def _from_lines(codes, where, args):
    """All the lines of the items, ranked on small columns first; the rest is fetched for the few that are kept."""
    return frappe.db.sql(
        f"""select {FIELDS}, r.mine
            from (
                select l.name as line, l.parent as invoice, {INV}.customer = %(customer)s as mine,
                    row_number() over (partition by l.item_code, {INV}.customer = %(customer)s order by {NEWEST}) as place
                from `tabSales Invoice Item` l force index (item_code)
                straight_join {INV} on {INV}.name = l.parent
                where l.item_code in %(items)s and {where}
            ) r
            join `tabSales Invoice Item` l on l.name = r.line
            join {INV} on {INV}.name = r.invoice
            where r.place <= if(r.mine, {ROWS}, {OTHERS})
            order by r.place""",
        {**args, "items": codes},
        as_dict=True,
    )


def _from_newest(code, where, args):
    """(mine, others) of a popular item, read from the newest invoices back; None when the recent ones are not enough."""
    since = frappe.db.sql(f"select posting_date from {INV} order by posting_date desc limit 1 offset {RECENT}")
    since = since[0][0] if since else "1900-01-01"
    others = _walk(code, "posting_date", f"{where} and {INV}.customer != %(customer)s", {**args, "since": since}, OTHERS)
    if len(others) < OTHERS:
        return None
    mine = []
    if args["customer"]:
        mine = _walk(code, "customer", f"{where} and {INV}.customer = %(customer)s", {**args, "since": "1900-01-01"}, ROWS)
    return mine, others


def _walk(code, index, where, args, limit):
    def read(fields, order, since):
        return frappe.db.sql(
            f"""select {fields} from {INV} force index ({index})
                straight_join `tabSales Invoice Item` l force index (parent) on l.parent = {INV}.name
                where l.item_code = %(item)s and {INV}.posting_date >= %(since)s and {where}
                order by {order} limit {limit}""",
            {**args, "item": code, "since": since},
            as_dict=True,
        )

    # by date alone the index gives the order and it stops early; then the exact order within those dates
    dates = read(f"{INV}.posting_date", f"{INV}.posting_date desc", args["since"])
    return read(FIELDS, NEWEST, dates[-1].posting_date) if dates else []
