"""Upload items (RG Spare): one button on the Item list takes a Tally-style item sheet (CSV or Excel).

- Items not in ERPNext yet are handed to ERPNext's own Data Import (Item, Insert New Records) as a clean sheet with
  their group, unit, selling rate and one alias per row; Data Import makes them, logs every row and shows failures.
- Items that already exist keep everything they have and only get the aliases they are missing (the app's own
  Item Alias rows), so the same sheet can be uploaded again safely.
- A sheet of up to INLINE_MAX items is loaded straight away, in the request itself, so it never waits for a
  background worker. A bigger sheet runs as a background job; the screen says when it is still waiting to start.

Two kinds of sheet are read:
1. A sheet with a header row. Columns are found by name, in any order; title rows above the header are skipped:
   - item (required): Name, Item Name, Item Code, Name of Item, Stock Item, Item, Particulars
   - aliases: Alias, Aliases, Other Names, or Alias 1, Alias 2 ... (several in one cell separated by ";" or new
     lines; the same item may also repeat on several rows, one alias per row)
   - group: Under, Item Group, Group, Stock Group, Category; unit: Units, Unit, UOM, Stock UOM, Base Unit
   - rate: Selling Rate, Rate, Price, MRP, Standard Rate, Standard Selling Rate
   Groups and units the ERP doesn't have are reported, and those items go under the default group / unit.
2. The owner's Tally item list as Excel (.xlsx), no header, one name per row, told apart by the cell's font:
   - bold = a group. A bold row straight after another bold row is the sub group of the first (main group);
     a bold row followed by items is a sub group of the current main group.
   - italic = an item, in the current sub group (or the main group if there is no sub group yet).
   - plain (indented) = an alias of the item above it.
   Missing groups are made (main group as a group, its sub groups under it). Only Excel keeps bold and italic,
   so a CSV of this list is refused with a message to upload the Excel file.

A login limited to one item group (RG Panel: the main group "MD", by a User Permission) uploads into that group's tree
only: groups from the sheet are made under it (the sheet's own main group MD is that group), a sheet group whose name
already belongs to another store's tree puts those items straight into the login's own group (no name is changed), and
an item whose name already exists under another store is left alone and listed ("other_store"), because one item name
can exist once. Such a login needs only the right to create items, not to import data. Viberp."""
import csv
import io
from urllib.parse import urlparse

import frappe
from frappe import _
from frappe.core.doctype.user_permission.user_permission import get_user_permissions
from frappe.query_builder.functions import Count
from frappe.utils import flt

from sarkarneel531_erp.vibe_parts.item_alias import ROW_DT, SEARCH, TABLE, _split_aliases, _unique, search_text

EVENT = "vibe_item_upload"
HEADERS = {
    "name": {"name", "item name", "item code", "name of item", "stock item", "item", "particulars"},
    "alias": {"alias", "aliases", "other names", "other name"},
    "group": {"under", "item group", "group", "stock group", "category"},
    "uom": {"units", "unit", "uom", "stock uom", "base unit", "base units"},
    "rate": {"selling rate", "rate", "price", "mrp", "standard rate", "standard selling rate"},
}
# Item fields written to the Data Import sheet, in column order
IMPORT_FIELDS = ["item_code", "item_name", "item_group", "stock_uom", "is_stock_item", "standard_rate"]
SHOW = 25  # how many examples of each problem are listed back
EVERY = 200  # progress is sent every this many items
INLINE_MAX = 250  # sheets up to this many items load at once, without a background job
ROOT_GROUP = "All Item Groups"


def _home_group(user=None):
    """The one item group this login is limited to (a User Permission), else None (RG Spare, the owner, RG Shop-1)."""
    perms = get_user_permissions(user or frappe.session.user).get("Item Group") or []
    values = {p.get("doc") for p in perms}
    # a User Permission on a group also lists the groups below it: the one group is the top of that list
    tops = [v for v in values if frappe.db.get_value("Item Group", v, "parent_item_group") not in values]
    return tops[0] if len(tops) == 1 else None


def _tree(group):
    """The group and every group below it."""
    lft, rgt = frappe.db.get_value("Item Group", group, ["lft", "rgt"]) or (None, None)
    if lft is None:
        return {group}
    return set(frappe.get_all("Item Group", filters={"lft": [">=", lft], "rgt": ["<=", rgt]}, pluck="name"))


def _import_columns():
    """Data Import headers as this ERP labels the fields today ("Label (fieldname)"), so a renamed label
    (here Item Code is shown as "Item Name") still maps to the right field; alias rows as "table.field"."""
    meta = frappe.get_meta("Item")
    return [f"{meta.get_label(f)} ({f})" for f in IMPORT_FIELDS] + [f"{TABLE}.alias_name"]


def _key(h):
    return " ".join(str(h or "").replace("_", " ").split()).lower()


def _is_xlsx(file_doc):
    return (file_doc.file_name or file_doc.file_url or "").lower().endswith(".xlsx")


def _rows(file_doc):
    content = file_doc.get_content()
    if _is_xlsx(file_doc):
        from frappe.utils.xlsxutils import read_xlsx_file_from_attached_file

        return read_xlsx_file_from_attached_file(fcontent=content) or []
    if isinstance(content, bytes):
        content = content.decode("utf-8-sig", errors="replace")
    return list(csv.reader(io.StringIO(content.lstrip("﻿"))))


def _styled_rows(file_doc):
    """[(kind, text)] for each filled row of the first sheet: kind is group (bold), item (italic) or alias
    (neither), from the font of the row's first filled cell."""
    from openpyxl import load_workbook

    content = file_doc.get_content()
    if isinstance(content, str):
        content = content.encode("latin-1")
    ws = load_workbook(io.BytesIO(content), data_only=True).worksheets[0]
    out = []
    for row in ws.iter_rows():
        cell = next((c for c in row if c.value is not None and str(c.value).strip()), None)
        if cell is None:
            continue
        font = cell.font
        kind = "group" if font is not None and font.b else "item" if font is not None and font.i else "alias"
        out.append((kind, str(cell.value).strip()))
    return out


def _store_heading(text):
    """The Company a heading cell names (its name or its store name, any letter case), else None."""
    from sarkarneel531_erp.vibe_parts.company_stores import NAME_FIELD

    t = (text or "").strip().casefold()
    for c in frappe.get_all("Company", fields=["name", NAME_FIELD]):
        if t and t in {c.name.casefold(), (c.get(NAME_FIELD) or "").strip().casefold()}:
            return c.name
    return None


def _read_layout(styled):
    """The Tally item list (bold groups, italic items, plain aliases) as read_sheet's result. A first row that is one
    cell naming a store (RG Spare, or RG Spare) says which store the items belong to: they go under that store's top
    group. Without it they go under the uploading login's own store."""
    wanted = {}
    store = None
    if styled and styled[0][0] == "group" and _store_heading(styled[0][1]):
        store = _store_heading(styled[0][1])
        styled = styled[1:]
    main = sub = last = None
    for i, (kind, text) in enumerate(styled):
        if kind == "group":
            if i + 1 < len(styled) and styled[i + 1][0] == "group":
                main, sub = text, None
            else:
                sub = text
            last = None
        elif kind == "item":
            group = sub or main or ""
            parent = main if sub else None
            entry = wanted.setdefault(text, {"aliases": [], "group": group, "parent_group": parent, "uom": "", "rate": "",
                                             "layout": 1, "store": store})
            last = entry
        elif last is not None:
            last["aliases"].extend(_split_aliases(text))
    return wanted


def _columns(header):
    keys = [_key(h) for h in header]
    cols = {f: next((i for i, k in enumerate(keys) if k in names), None) for f, names in HEADERS.items() if f != "alias"}
    cols["alias"] = [i for i, k in enumerate(keys) if k in HEADERS["alias"] or (k.startswith("alias") and k[5:].strip().isdigit())]
    return cols


def _file(file_url):
    """The File record of an upload. A link to a file of this same site is read as that site file."""
    path = urlparse(file_url).path if file_url.startswith(("http://", "https://")) else file_url
    for url in dict.fromkeys([path, file_url]):
        name = frappe.db.get_value("File", {"file_url": url, "is_folder": 0}, "name")
        if name:
            return frappe.get_doc("File", name)
    frappe.throw(_("The uploaded file {0} was not found.").format(file_url))


def read_sheet(file_url):
    """{item name: {"aliases": [...], "group", "uom", "rate"}} from the uploaded file, in sheet order.
    Items from the Tally list layout also carry "parent_group" (their main group) and "layout": 1."""
    file_doc = _file(file_url)
    rows = [r for r in _rows(file_doc) if any(str(c or "").strip() for c in r)]
    head_at = next((i for i, r in enumerate(rows[:15]) if _columns(r)["name"] is not None), None)
    if head_at is None:
        if _is_xlsx(file_doc):
            styled = _styled_rows(file_doc)
            kinds = {k for k, _t in styled}
            if "group" in kinds and "item" in kinds:
                return _read_layout(styled)
        first = rows[0] if rows else []
        frappe.throw(
            _("The sheet needs an item column (Name, Item Name or Item Code). Its first row has: {0}").format(
                ", ".join(str(h) for h in first if h) or _("nothing")
            )
            + "<br><br>"
            + _("For the Tally item list (groups in bold, items in italic, aliases indented below), upload the "
                "Excel (.xlsx) file: a CSV loses the bold and italic, so groups, items and aliases can't be told apart."),
            title=_("Columns not found"),
        )
    cols = _columns(rows[head_at])

    def cell(r, i):
        return str(r[i] if i is not None and i < len(r) and r[i] is not None else "").strip()

    wanted = {}
    for r in rows[head_at + 1 :]:
        item = cell(r, cols["name"])
        if not item:
            continue
        entry = wanted.setdefault(item, {"aliases": [], "group": "", "uom": "", "rate": ""})
        entry["aliases"].extend(a for i in cols["alias"] for a in _split_aliases(cell(r, i)))
        for f in ("group", "uom", "rate"):
            entry[f] = entry[f] or cell(r, cols[f])
    return wanted


@frappe.whitelist(methods=["POST"])
def start(file_url: str):
    """Check the sheet and load it. A small sheet is loaded now and its result returned ("done": 1);
    a big one is queued, and its progress and result come back on screen."""
    frappe.has_permission("Item", "create", throw=True)
    frappe.has_permission("Item", "write", throw=True)
    if not _home_group():
        frappe.has_permission("Data Import", "create", throw=True)
    wanted = read_sheet(file_url)
    if not wanted:
        frappe.throw(_("No item names were found in the sheet."))
    if len(wanted) <= INLINE_MAX:
        result = upload(wanted, file_url, inline=True)
        return {"done": 1, "items_in_sheet": len(wanted), "result": result,
                "import": _import_counts(result["data_import"]) if result["data_import"] else None}
    # standard queue: it always has a worker here (the long queue may not, so uploads sat waiting)
    frappe.enqueue(
        "sarkarneel531_erp.vibe_parts.item_upload.run",
        queue="default",
        timeout=7200,
        file_url=file_url,
        user=frappe.session.user,
        job_id=f"vibe_item_upload_default::{file_url}",
        deduplicate=True,
    )
    return {"done": 0, "items_in_sheet": len(wanted)}


def run(file_url, user):
    frappe.publish_realtime(EVENT, {"stage": "started"}, user=user)
    try:
        result = upload(read_sheet(file_url), file_url, user)
        frappe.publish_realtime(EVENT, {"stage": "aliases_done", **result}, user=user, after_commit=True)
    except Exception:
        frappe.log_error(title="Upload items failed")
        frappe.publish_realtime(EVENT, {"stage": "failed"}, user=user)
        raise


def _by_case(doctype):
    return {n.casefold(): n for n in frappe.get_all(doctype, pluck="name")}


def _ensure_groups(wanted, out, home=None, mine=None, default_store=None):
    """Make the item groups a Tally list layout names: each main group as a group under All Item Groups,
    each sub group under its main group. Groups already in the ERP (any letter case) are used as they are.
    `mine` (the login's own group tree, a set) grows with every group made here."""
    pairs = list(dict.fromkeys((d.get("store") or default_store, d.get("parent_group"), d["group"]) for d in wanted.values() if d.get("layout") and d["group"]))
    if not pairs:
        return
    groups = _by_case("Item Group")
    root = home or (ROOT_GROUP if frappe.db.exists("Item Group", ROOT_GROUP) else None)

    def make(name, parent, is_group):
        have = groups.get(name.casefold())
        if have and mine is not None and have not in mine:
            return home  # another store's group of that name: this login's items go straight into its own group
        if have:
            if is_group and not frappe.db.get_value("Item Group", have, "is_group"):
                doc = frappe.get_doc("Item Group", have)
                doc.is_group = 1
                doc.save()
            return have
        doc = frappe.get_doc({"doctype": "Item Group", "item_group_name": name, "parent_item_group": parent,
                              "is_group": is_group}).insert()
        groups[name.casefold()] = doc.name
        if mine is not None:
            mine.add(doc.name)
        out["groups_added"] += 1
        return doc.name

    tops, mains = {}, {}
    for store, parent, group in pairs:
        top = root
        if store:
            if store not in tops:
                tops[store] = make(store, root, 1)
            top = tops[store]
        under = top
        if parent:
            if (store, parent) not in mains:
                mains[(store, parent)] = make(parent, top, 1)
            under = mains[(store, parent)]
        if (store, group) not in mains:
            make(group, under, 0)


def upload(wanted, file_url, user=None, inline=False):
    names = list(wanted)
    home = _home_group(user)
    mine = _tree(home) if home else None
    found = {}
    for i in range(0, len(names), 1000):
        for it in frappe.get_all("Item", filters={"name": ["in", names[i : i + 1000]]}, fields=["name", "item_name", "item_code", "item_group"]):
            found[it.name.casefold()] = it
    existing = {}
    for r in frappe.get_all(ROW_DT, filters={"parenttype": "Item", "parentfield": TABLE}, fields=["parent", "alias_name"],
                            order_by="parent asc, idx asc"):
        existing.setdefault(r.parent, []).append(r.alias_name)

    out = {"items_in_sheet": len(wanted), "existing": 0, "updated": 0, "aliases_added": 0, "new_items": 0,
           "groups_added": 0, "unknown_groups": [], "unknown_units": [], "data_import": None, "other_store": []}
    from sarkarneel531_erp.vibe_parts.company_stores import user_company

    _ensure_groups(wanted, out, home, mine, user_company(user or frappe.session.user))
    new_items = []
    total = len(wanted)
    for n, (sheet_name, data) in enumerate(wanted.items(), 1):
        aliases = _unique(data["aliases"])
        it = found.get(sheet_name.casefold())
        if not it:
            new_items.append((sheet_name, data, aliases))
        elif mine is not None and it.item_group not in mine:
            # the name already belongs to another store's items: one item name exists once, so it is left alone
            if len(out["other_store"]) < SHOW:
                out["other_store"].append(sheet_name)
        else:
            out["existing"] += 1
            have = existing.get(it.name, [])
            keys = {a.casefold() for a in have}
            new = [a for a in aliases if a.casefold() not in keys]
            if new:
                for idx, a in enumerate(new, len(have) + 1):
                    frappe.get_doc({"doctype": ROW_DT, "parent": it.name, "parenttype": "Item", "parentfield": TABLE,
                                    "idx": idx, "alias_name": a}).db_insert()
                text = "\n".join(have + new)
                frappe.db.set_value("Item", it.name, {"custom_aliases": text,
                                                      SEARCH: search_text(text, it.item_name, it.item_code)})
                existing[it.name] = have + new
                out["updated"] += 1
                out["aliases_added"] += len(new)
        if user and (n % EVERY == 0 or n == total):
            frappe.publish_realtime(EVENT, {"stage": "aliases", "progress": n, "total": total}, user=user)

    if new_items:
        out["new_items"] = len(new_items)
        out["data_import"] = _start_data_import(new_items, file_url, out, inline, home, mine)
    return out


def _start_data_import(new_items, file_url, out, inline=False, home=None, mine=None):
    """Write the new items as an ERPNext Data Import sheet (one alias per row) and run ERPNext's own import:
    now, in this request, when inline; otherwise as ERPNext's own background job."""
    groups, uoms = _by_case("Item Group"), _by_case("UOM")
    default_group = home or frappe.db.get_single_value("Stock Settings", "item_group") or ROOT_GROUP
    default_uom = frappe.db.get_single_value("Stock Settings", "stock_uom") or "Nos"
    unknown_groups, unknown_units = [], []
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(_import_columns())
    for name, data, aliases in new_items:
        group = groups.get(data["group"].casefold()) if data["group"] else default_group
        if not group:
            if data["group"] not in unknown_groups:
                unknown_groups.append(data["group"])
            group = default_group
        if mine is not None and group not in mine:
            group = home  # the name belongs to another store's tree
        uom = uoms.get(data["uom"].casefold()) if data["uom"] else default_uom
        if not uom:
            if data["uom"] not in unknown_units:
                unknown_units.append(data["uom"])
            uom = default_uom
        rate = flt(str(data["rate"]).replace(",", "")) if data["rate"] else ""
        w.writerow([name, name, group, uom, 1, rate, aliases[0] if aliases else ""])
        for a in aliases[1:]:
            w.writerow(["", "", "", "", "", "", a])
    out["unknown_groups"], out["unknown_units"] = unknown_groups[:SHOW], unknown_units[:SHOW]
    base = (urlparse(file_url).path.rsplit("/", 1)[-1] or "items").rsplit(".", 1)[0]
    sheet = frappe.get_doc({"doctype": "File", "file_name": f"{base}-new-items.csv", "is_private": 1,
                            "content": buf.getvalue()}).insert(ignore_permissions=True)
    di = frappe.get_doc({"doctype": "Data Import", "reference_doctype": "Item", "import_type": "Insert New Records",
                         "import_file": sheet.file_url, "mute_emails": 1}).insert(ignore_permissions=True)
    if inline:
        # the same function ERPNext's background job runs, called here so a small sheet needs no worker
        from frappe.core.doctype.data_import.data_import import start_import as run_import

        run_import(di.name)
    else:
        di.start_import()
    return di.name


def _import_counts(data_import):
    log = frappe.qb.DocType("Data Import Log")
    rows = (
        frappe.qb.from_(log)
        .select(log.success, Count(log.name).as_("n"))
        .where(log.data_import == data_import)
        .groupby(log.success)
    ).run(as_dict=True)
    return {
        "status": frappe.db.get_value("Data Import", data_import, "status"),
        "imported": sum(r.n for r in rows if r.success),
        "failed": sum(r.n for r in rows if not r.success),
    }


@frappe.whitelist(methods=["GET"])
def import_result(data_import: str):
    """Read-only: how a Data Import of items ended - status, rows imported and rows that failed."""
    if not _home_group():
        frappe.has_permission("Data Import", "read", doc=data_import, throw=True)
    else:
        frappe.has_permission("Item", "create", throw=True)
    return _import_counts(data_import)
