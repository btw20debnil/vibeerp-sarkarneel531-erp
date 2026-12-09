"""Upload items (RG Spare): one button on the Item list takes a Tally-style item sheet (CSV or Excel).

- Items not in ERPNext yet are handed to ERPNext's own Data Import (Item, Insert New Records) as a clean sheet with
  their group, unit, selling rate and one alias per row; Data Import makes them, logs every row and shows failures.
- Items that already exist keep everything they have and only get the aliases they are missing (the app's own
  Item Alias rows), so the same sheet can be uploaded again safely.
- A sheet of up to INLINE_MAX items is loaded straight away, in the request itself, so it never waits for a
  background worker. A bigger sheet runs as a background job; the screen says when it is still waiting to start.

Columns are found by name, in any order; title rows above the header (as Tally prints them) are skipped:
- item (required): Name, Item Name, Item Code, Name of Item, Stock Item, Item, Particulars
- aliases: Alias, Aliases, Other Names, or Alias 1, Alias 2 ... (several in one cell separated by ";" or new lines;
  the same item may also repeat on several rows, one alias per row)
- group: Under, Item Group, Group, Stock Group, Category; unit: Units, Unit, UOM, Stock UOM, Base Unit
- rate: Selling Rate, Rate, Price, MRP, Standard Rate, Standard Selling Rate
Groups and units the ERP doesn't have are reported, and those items go under the default group / unit. Viberp."""
import csv
import io
from urllib.parse import urlparse

import frappe
from frappe import _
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


def _import_columns():
    """Data Import headers as this ERP labels the fields today ("Label (fieldname)"), so a renamed label
    (here Item Code is shown as "Item Name") still maps to the right field; alias rows as "table.field"."""
    meta = frappe.get_meta("Item")
    return [f"{meta.get_label(f)} ({f})" for f in IMPORT_FIELDS] + [f"{TABLE}.alias_name"]


def _key(h):
    return " ".join(str(h or "").replace("_", " ").split()).lower()


def _rows(file_doc):
    content = file_doc.get_content()
    name = (file_doc.file_name or file_doc.file_url or "").lower()
    if name.endswith(".xlsx"):
        from frappe.utils.xlsxutils import read_xlsx_file_from_attached_file

        return read_xlsx_file_from_attached_file(fcontent=content) or []
    if isinstance(content, bytes):
        content = content.decode("utf-8-sig", errors="replace")
    return list(csv.reader(io.StringIO(content.lstrip("﻿"))))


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
    """{item name: {"aliases": [...], "group", "uom", "rate"}} from the uploaded file, in sheet order."""
    rows = [r for r in _rows(_file(file_url)) if any(str(c or "").strip() for c in r)]
    head_at = next((i for i, r in enumerate(rows[:15]) if _columns(r)["name"] is not None), None)
    if head_at is None:
        first = rows[0] if rows else []
        frappe.throw(
            _("The sheet needs an item column (Name, Item Name or Item Code). Its first row has: {0}").format(
                ", ".join(str(h) for h in first if h) or _("nothing")
            ),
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


def upload(wanted, file_url, user=None, inline=False):
    names = list(wanted)
    found = {}
    for i in range(0, len(names), 1000):
        for it in frappe.get_all("Item", filters={"name": ["in", names[i : i + 1000]]}, fields=["name", "item_name", "item_code"]):
            found[it.name.casefold()] = it
    existing = {}
    for r in frappe.get_all(ROW_DT, filters={"parenttype": "Item", "parentfield": TABLE}, fields=["parent", "alias_name"],
                            order_by="parent asc, idx asc"):
        existing.setdefault(r.parent, []).append(r.alias_name)

    out = {"items_in_sheet": len(wanted), "existing": 0, "updated": 0, "aliases_added": 0, "new_items": 0,
           "unknown_groups": [], "unknown_units": [], "data_import": None}
    new_items = []
    total = len(wanted)
    for n, (sheet_name, data) in enumerate(wanted.items(), 1):
        aliases = _unique(data["aliases"])
        it = found.get(sheet_name.casefold())
        if not it:
            new_items.append((sheet_name, data, aliases))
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
        out["data_import"] = _start_data_import(new_items, file_url, out, inline)
    return out


def _start_data_import(new_items, file_url, out, inline=False):
    """Write the new items as an ERPNext Data Import sheet (one alias per row) and run ERPNext's own import:
    now, in this request, when inline; otherwise as ERPNext's own background job."""
    groups, uoms = _by_case("Item Group"), _by_case("UOM")
    default_group = frappe.db.get_single_value("Stock Settings", "item_group") or "All Item Groups"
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
                            "content": buf.getvalue()}).insert()
    di = frappe.get_doc({"doctype": "Data Import", "reference_doctype": "Item", "import_type": "Insert New Records",
                         "import_file": sheet.file_url, "mute_emails": 1}).insert()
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
    frappe.has_permission("Data Import", "read", doc=data_import, throw=True)
    return _import_counts(data_import)
