"""What an item was sold for before, for the side panel on the Sales Order and Sales Invoice screens.

For each item asked for: the last sales to this customer, and below them the last sales to other customers. Counts the
company's Sales Invoices, drafts too and marked as such (cancelled ones, returns and free items left out). A login sees only the invoices it could open from
its own Sales Invoice list, because the rows show customers' names and rates."""

import frappe
from frappe.desk.reportview import build_match_conditions

ROWS = 10
MAX_ITEMS = 60
POPULAR = 1000  # an item with more lines than this is looked up from the newest invoices back
RECENT = 1500  # how many invoices back that goes before reading all the item's lines instead

INV = "`tabSales Invoice`"
FIELDS = f"l.item_code, l.qty, l.uom, l.rate, {INV}.name, {INV}.docstatus, {INV}.posting_date, {INV}.customer_name"
NEWEST = f"{INV}.posting_date desc, {INV}.posting_time desc, {INV}.creation desc, l.idx"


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
    return out


def _fill(entry, mine, others):
    for r in mine:
        entry["mine"].append(_row(r))
    for r in others:
        entry["others"].append({**_row(r), "customer": r.customer_name})


def _row(r):
    return {"date": str(r.posting_date), "qty": r.qty, "uom": r.uom, "rate": r.rate, "name": r.name, "draft": int(r.docstatus == 0)}


def _popular(codes):
    """The items with more than POPULAR lines (stops counting there)."""
    one = f"(select %s as code from `tabSales Invoice Item` where item_code = %s limit 1 offset {POPULAR})"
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
            where r.place <= {ROWS}
            order by r.place""",
        {**args, "items": codes},
        as_dict=True,
    )


def _from_newest(code, where, args):
    """(mine, others) of a popular item, read from the newest invoices back; None when the recent ones are not enough."""
    since = frappe.db.sql(f"select posting_date from {INV} order by posting_date desc limit 1 offset {RECENT}")
    since = since[0][0] if since else "1900-01-01"
    others = _walk(code, "posting_date", f"{where} and {INV}.customer != %(customer)s", {**args, "since": since})
    if len(others) < ROWS:
        return None
    mine = []
    if args["customer"]:
        mine = _walk(code, "customer", f"{where} and {INV}.customer = %(customer)s", {**args, "since": "1900-01-01"})
    return mine, others


def _walk(code, index, where, args):
    def read(fields, order, since):
        return frappe.db.sql(
            f"""select {fields} from {INV} force index ({index})
                straight_join `tabSales Invoice Item` l force index (parent) on l.parent = {INV}.name
                where l.item_code = %(item)s and {INV}.posting_date >= %(since)s and {where}
                order by {order} limit {ROWS}""",
            {**args, "item": code, "since": since},
            as_dict=True,
        )

    # by date alone the index gives the order and it stops early; then the exact order within those dates
    dates = read(f"{INV}.posting_date", f"{INV}.posting_date desc", args["since"])
    return read(FIELDS, NEWEST, dates[-1].posting_date) if dates else []
