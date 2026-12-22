"""Purchase Invoice: Excel import and export in the Tally "Purchase Register" layout (sheet MyPurchaseRegister, one row
per invoice line). Import makes one draft purchase invoice per Inv No in the login's company; the Inv No is kept in
custom_import_no so the same file imported again skips what is already in. Runs as the logged-in user. Viberp."""
import io
import json

import frappe
from frappe import _
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.utils import cint, flt, getdate

DT = "Purchase Invoice"
SHEET = "MyPurchaseRegister"
HEADERS = ["S. No.", "Inv No", "Educational", "Ref No.", "Supplier Name", "Stock Item Name", "Alias", "Quality",
           "Qty", "Rate", "Amount"]
FIELD = "custom_import_no"


def setup():
    create_custom_fields({DT: [{"fieldname": FIELD, "label": "Import No", "fieldtype": "Data", "read_only": 1,
                                "no_copy": 1, "in_standard_filter": 1, "insert_after": "bill_date", "print_hide": 1}]},
                         update=True)


def _company():
    from sarkarneel531_erp.vibe_parts.company_stores import user_company

    return user_company()


def _text(v):
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return str(v).strip()


def _rows(content):
    """The data rows of the file as dicts keyed by header (the Supplier/Customer Name column is accepted either way)."""
    import openpyxl

    try:
        wb = openpyxl.load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    except Exception:
        frappe.throw(_("This file could not be read. Save it as an Excel workbook (.xlsx) and try again."))
    ws = wb[SHEET] if SHEET in wb.sheetnames else wb.worksheets[0]
    it = ws.iter_rows(values_only=True)
    head = None
    for row in it:
        cells = [_text(c) for c in row]
        if "Inv No" in cells:
            head = cells
            break
    if not head:
        frappe.throw(_("No header row with 'Inv No' was found in the file."))
    pos = {h: i for i, h in enumerate(head) if h}
    if "Supplier Name" not in pos and "Customer Name" in pos:
        pos["Supplier Name"] = pos["Customer Name"]
    missing = [h for h in ("Inv No", "Supplier Name", "Stock Item Name", "Qty", "Rate") if h not in pos]
    if missing:
        frappe.throw(_("Columns missing in the file: {0}").format(", ".join(missing)))
    out = []
    for n, row in enumerate(it, start=2):
        get = lambda h: row[pos[h]] if h in pos and pos[h] < len(row) else None  # noqa: E731
        if not _text(get("Inv No")):
            continue
        out.append({"row": n, "sno": cint(_text(get("S. No.")) or 0), "inv": _text(get("Inv No")), "date": get("Educational"),
                    "ref": _text(get("Ref No.")), "party": _text(get("Supplier Name")), "item": _text(get("Stock Item Name")),
                    "alias": _text(get("Alias")), "qty": flt(get("Qty")), "rate": flt(get("Rate")), "amount": flt(get("Amount"))})
    return out


def _find_item(name, alias):
    for text in (name, alias):
        if not text:
            continue
        for f in ("name", "item_name"):
            hit = frappe.get_list("Item", filters={f: text, "disabled": 0}, pluck="name", limit=1)
            if hit:
                return hit[0]
        hit = frappe.get_list("Item Alias", filters={"alias_name": text, "parenttype": "Item"}, pluck="parent", limit=1,
                              parent_doctype="Item") if frappe.db.exists("DocType", "Item Alias") else []
        if hit:
            return hit[0]
    return None


def _find_supplier(name):
    for f in ("name", "supplier_name"):
        hit = frappe.get_list("Supplier", filters={f: name}, pluck="name", limit=1)
        if hit:
            return hit[0]
    return None


def _plan(file_url):
    frappe.has_permission(DT, "create", throw=True)
    fdoc = frappe.get_doc("File", {"file_url": file_url})
    if fdoc.owner != frappe.session.user and not fdoc.has_permission("read"):
        frappe.throw(_("Not permitted"), frappe.PermissionError)
    company = _company()
    groups = {}
    for r in _rows(fdoc.get_content()):
        groups.setdefault(r["inv"], []).append(r)
    from sarkarneel531_erp.vibe_parts.store_transfer import is_receiver, sender

    receiver = is_receiver(company)
    plans = []
    for inv, lines in groups.items():
        lines.sort(key=lambda x: (x["sno"], x["row"]))
        first = lines[0]
        p = {"inv": inv, "party": first["party"], "ref": first["ref"], "lines": len(lines), "problems": [],
             "qty": sum(x["qty"] for x in lines), "total": sum(x["qty"] * x["rate"] for x in lines), "status": "ok"}
        try:
            p["date"] = str(getdate(first["date"])) if first["date"] else None
        except Exception:
            p["date"] = None
        if not p["date"]:
            p["problems"].append(_("No valid date"))
        if frappe.db.exists(DT, {FIELD: inv, "company": company, "docstatus": ["!=", 2]}) or \
                frappe.db.exists(DT, {"name": inv, "company": company, "docstatus": ["!=", 2]}):  # our own export
            p["status"] = "skip"
            p["problems"].append(_("Already imported"))
        p["supplier"] = _find_supplier(first["party"]) if first["party"] else None
        if not first["party"]:
            p["problems"].append(_("No supplier name"))
        elif not p["supplier"]:
            if receiver and first["party"] != sender():
                p["problems"].append(_("Unknown supplier {0} (this store buys only from {1})").format(first["party"], sender()))
            else:
                p["new_supplier"] = 1
        for x in lines:
            x["item_code"] = _find_item(x["item"], x["alias"])
            if not x["item_code"]:
                p["problems"].append(_("Unknown item {0} (row {1})").format(x["item"] or x["alias"], x["row"]))
            if x["qty"] <= 0 or x["qty"] != int(x["qty"]):
                p["problems"].append(_("Qty must be a whole number above 0 (row {0})").format(x["row"]))
        if p["status"] == "ok" and p["problems"]:
            p["status"] = "error"
        p["_lines"] = lines
        plans.append(p)
    return company, plans


def _public(plans):
    return [{k: v for k, v in p.items() if not k.startswith("_")} for p in plans]


@frappe.whitelist(methods=["POST"])
def preview(file_url: str):
    company, plans = _plan(file_url)
    return {"company": company, "invoices": _public(plans)}


@frappe.whitelist(methods=["POST"])
def run_import(file_url: str, submit: int = 0):
    from sarkarneel531_erp.vibe_parts.company_stores import store_name
    from sarkarneel531_erp.vibe_parts.credit_sale_store import user_store
    from sarkarneel531_erp.vibe_parts.inter_store import ensure_party

    company, plans = _plan(file_url)
    store = user_store(company)
    billed_as = frappe.get_meta("Purchase Invoice Item").has_field("custom_billed_as")
    for p in plans:
        if p["status"] != "ok":
            continue
        sp = "vibe_pxls"
        frappe.db.savepoint(sp)
        try:
            supplier = p["supplier"] or ensure_party("Supplier", p["party"], store_name(company))
            pi = frappe.new_doc(DT)
            pi.company = company
            pi.supplier = supplier
            pi.posting_date = p["date"]
            pi.set_posting_time = 1
            pi.bill_no = p["ref"] or None
            pi.bill_date = p["date"] if p["ref"] else None
            pi.set(FIELD, p["inv"])
            if store:
                pi.update_stock = 1
                pi.set_warehouse = store
            for x in p["_lines"]:
                line = {"item_code": x["item_code"], "qty": x["qty"], "rate": x["rate"]}
                if store:
                    line["warehouse"] = store
                if billed_as and x["alias"]:
                    line["custom_billed_as"] = x["alias"]
                pi.append("items", line)
            pi.insert()
            if cint(submit):
                pi.submit()
            p["name"] = pi.name
            p["status"] = "done"
            p["total"] = pi.grand_total
        except Exception as e:
            frappe.db.rollback(save_point=sp)
            frappe.clear_messages()
            p["status"] = "error"
            p["problems"].append(frappe.utils.strip_html(str(e)) or e.__class__.__name__)
    return {"company": company, "invoices": _public(plans)}


@frappe.whitelist(methods=["GET"])
def export(filters: str | None = None, names: str | None = None):
    """The invoices of the list (its filters, or only the ticked ones) as an .xlsx in the import layout."""
    import openpyxl

    frappe.has_permission(DT, "read", throw=True)
    flt_ = json.loads(filters) if filters else []
    flt_ = [f[1:] if isinstance(f, list) and len(f) == 4 else f for f in flt_]
    flt_.append(["docstatus", "!=", 2])
    chosen = json.loads(names) if names else []
    if chosen:
        flt_.append(["name", "in", chosen])
    invs = frappe.get_list(DT, filters=flt_, fields=["name", "posting_date", "bill_no", "supplier", "supplier_name"],
                           order_by="posting_date asc, name asc", limit_page_length=0)
    billed_as = frappe.get_meta("Purchase Invoice Item").has_field("custom_billed_as")
    fields = ["parent", "idx", "item_code", "item_name", "qty", "rate", "amount"] + (["custom_billed_as"] if billed_as else [])
    lines = {}
    if invs:
        for r in frappe.get_all("Purchase Invoice Item", filters={"parent": ["in", [i.name for i in invs]],
                                                                  "parenttype": DT}, fields=fields, order_by="idx asc"):
            lines.setdefault(r.parent, []).append(r)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = SHEET
    ws.append(HEADERS)
    for inv in invs:
        for r in lines.get(inv.name, []):
            ws.append([str(r.idx), inv.name, getdate(inv.posting_date), inv.bill_no or "", inv.supplier_name or inv.supplier,
                       r.item_name or r.item_code, (r.get("custom_billed_as") or r.item_name or r.item_code),
                       "", flt(r.qty), flt(r.rate), flt(r.amount)])
    for row in ws.iter_rows(min_row=2, min_col=3, max_col=3):
        for c in row:
            c.number_format = "DD-MM-YYYY"
    buf = io.BytesIO()
    wb.save(buf)
    frappe.response["filename"] = "MyPurchaseRegister.xlsx"
    frappe.response["filecontent"] = buf.getvalue()
    frappe.response["type"] = "binary"
