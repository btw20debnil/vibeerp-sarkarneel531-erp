"""RG Spare: the item box on bills and orders (Sales Invoice, POS, Quotation, Sales Order, Delivery Note, Purchase
Order/Receipt/Invoice, Material Request, Stock Entry...) finds items while ignoring spaces, dashes, dots and every other
special character, and capitals. "Y11rm 001" finds "Y11- RM 001". An item's aliases (other names) find it too.
The box lists every match (all items when it is empty), up to SHOW_ALL, each as its name only (no group or other line
under it).

The forms point their item box here (public/js/vibe_item_search.js). ERPNext's own item search runs first and its
results come first, in its order. Items whose code, name or one of whose aliases match once special characters are left
out are added after them, through ERPNext's same search, so its filters (disabled items, sales or purchase items, the
customer's or supplier's items) still apply.

A store login does not see the items of a product line kept for another store (item group "Sold only at store",
store_masters.py)."""
import copy
import json
import re

import frappe
from erpnext.controllers.queries import item_query as _erpnext_item_query

from sarkarneel531_erp.vibe_parts.store_masters import blocked_groups

_SKIP = re.compile(r"[^0-9a-z\u0080-￿]+")
# the most lines the list holds: drawing many more than this slows the screen on every click
SHOW_ALL = 2000


def _norm(text):
    return _SKIP.sub("", (text or "").lower())


def _matches(q, limit, blocked=()):
    """Enabled items whose code, name or an alias contain q once special characters and capitals are left out.
    Aliases are kept apart by a ~ so the end of one and the start of the next never match together.
    Items of the blocked item groups (kept for another store) are left out."""
    return frappe.db.sql(
        """
        select name from `tabItem`
        where disabled = 0
          and (%(none_blocked)s = 1 or item_group not in %(blocked)s)
          and (lower(regexp_replace(name, '[^[:alnum:]]', '')) like %(q)s
               or lower(regexp_replace(ifnull(item_name, ''), '[^[:alnum:]]', '')) like %(q)s
               or lower(regexp_replace(regexp_replace(ifnull(custom_aliases, ''), '[\\n;]+', '~'), '[^[:alnum:]~]', '')) like %(q)s)
        order by
          case when lower(regexp_replace(name, '[^[:alnum:]]', '')) = %(exact)s then 0
               when lower(regexp_replace(name, '[^[:alnum:]]', '')) like %(start)s then 1
               when lower(regexp_replace(name, '[^[:alnum:]]', '')) like %(q)s then 2
               when lower(regexp_replace(ifnull(item_name, ''), '[^[:alnum:]]', '')) like %(q)s then 2 else 3 end,
          name
        limit %(limit)s
        """,
        {
            "q": f"%{q}%",
            "exact": q,
            "start": f"{q}%",
            "limit": limit,
            "none_blocked": 0 if blocked else 1,
            "blocked": tuple(blocked) or ("",),
        },
        pluck=True,
    )


def _parse(filters):
    if isinstance(filters, str):
        filters = json.loads(filters) if filters.strip() else None
    return copy.deepcopy(filters) if filters else None


def _without_groups(filters, groups):
    """The same filters, leaving out items of these item groups."""
    if not groups:
        return filters
    if not filters:
        return {"item_group": ["not in", groups]}
    if isinstance(filters, dict):
        filters.setdefault("item_group", ["not in", groups])
        return filters
    return list(filters) + [["Item", "item_group", "not in", groups]]


def _with_names(filters, names):
    """The same filters, narrowed to these items."""
    if not filters:
        return {"name": ["in", names]}
    if isinstance(filters, dict):
        filters["name"] = ["in", names]
        return filters
    return list(filters) + [["Item", "name", "in", names]]


def _key(row):
    return row.get("name") if isinstance(row, dict) else row[0]


def _name_only(rows, as_dict):
    """The drop-down writes every column after the first as a line under the name, so send the name alone.
    as_dict callers (the Advanced Search table) keep their columns."""
    if as_dict:
        return rows
    return [(r[0],) for r in rows]


@frappe.whitelist()
@frappe.validate_and_sanitize_search_inputs
def item_query(doctype, txt, searchfield, start, page_len, filters, as_dict=False):
    blocked = blocked_groups()
    filters = _without_groups(_parse(filters), blocked)
    page_len = max(int(page_len or 0), SHOW_ALL)
    rows = list(_erpnext_item_query(doctype, txt, searchfield, start, page_len, copy.deepcopy(filters), as_dict=as_dict) or [])
    q = _norm(txt)
    if len(q) < 2 or int(start or 0) > 0:
        return _name_only(rows, as_dict)
    have = {_key(r) for r in rows}
    extra = [n for n in _matches(q, page_len, blocked) if n not in have]
    if not extra:
        return _name_only(rows, as_dict)
    more = _erpnext_item_query(doctype, "", searchfield, 0, len(extra), _with_names(filters, extra), as_dict=as_dict) or []
    order = {n: i for i, n in enumerate(extra)}
    more = sorted(more, key=lambda r: order.get(_key(r), 999))
    return _name_only((rows + list(more))[: max(page_len, len(rows))], as_dict)


@frappe.whitelist(methods=["GET", "POST"])
def type_index():
    """What the item box may accept, Tally style (public/js/vibe_item_type_guard.js): every item name, code and other name
    the login can see, without spaces and symbols, joined by "~" so a typed text never matches across two names.
    Read-only; only the login's own store's items (and those shared with it)."""
    if not (frappe.has_permission("Item", "read") or frappe.has_permission("Item", "select")):
        return {"index": "", "count": 0}
    blocked = set(blocked_groups())
    parts = []
    rows = frappe.get_list("Item", filters={"disabled": 0}, fields=["name", "item_name", "item_group", "custom_aliases"],
                           limit_page_length=0)
    for r in rows:
        if r.item_group in blocked:
            continue
        names = {r.name, r.item_name, *re.split(r"[\n;]+", r.custom_aliases or "")}
        parts += [n for n in (_norm(x) for x in names if x) if n]
    return {"index": "~" + "~".join(parts) + "~", "count": len(rows)}
