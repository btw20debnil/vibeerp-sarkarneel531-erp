"""Sales Invoice Excel import / export in the Tally "MySalesRegister" layout (Viberp).
One sheet row per invoice line: S. No. (line no.), Inv No, Educational (the date), Ref No. (po_no), Customer Name,
Stock Item Name, Alias (billed as), Quality (blank), Qty, Rate, Amount. Import makes one draft per Inv No in the user's
default company and keeps the Inv No in custom_import_no, so the same file imported again skips what is already in."""
import datetime
import io
import json

import frappe
from frappe import _
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.utils import cint, flt, getdate

DT = "Sales Invoice"
SHEET = "MySalesRegister"
HEADERS = ["S. No.", "Inv No", "Educational", "Ref No.", "Customer Name", "Stock Item Name", "Alias", "Quality", "Qty",
           "Rate", "Amount"]
PARTY = "Customer Name"


def setup():
    create_custom_fields({DT: [{"fieldname": "custom_import_no", "label": "Import No", "fieldtype": "Data",
                                "insert_after": "po_no", "read_only": 1, "no_copy": 1, "in_standard_filter": 1,
                                "search_index": 1}]}, update=True)


# ---------- reading the sheet ----------

def _file_rows(file_url):
    from openpyxl import load_workbook

    name = frappe.db.get_value("File", {"file_url": file_url, "is_folder": 0}, "name")
    if not name:
        frappe.throw(_("The uploaded file {0} was not found.").format(file_url))
    content = frappe.get_doc("File", name).get_content()
    if isinstance(content, str):
        content = content.encode()
    try:
        wb = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    except Exception:
        frappe.throw(_("Please upload the Excel (.xlsx) sales register."))
    ws = wb[SHEET] if SHEET in wb.sheetnames else wb.worksheets[0]
    return [list(r) for r in ws.iter_rows(values_only=True)]


def _s(v):
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return str(v).strip()


def _date(v):
    if isinstance(v, datetime.datetime):
        return v.date()
    if isinstance(v, datetime.date):
        return v
    if isinstance(v, (int, float)) and v:
        return (datetime.datetime(1899, 12, 30) + datetime.timedelta(days=float(v))).date()
    s = _s(v)
    if not s:
        return None
    for fmt in ("%d-%m-%Y", "%d/%m/%Y", "%d.%m.%Y", "%d-%b-%Y", "%d-%b-%y", "%Y-%m-%d"):
        try:
            return datetime.datetime.strptime(s, fmt).date()
        except ValueError:
            pass
    try:
        return getdate(s)
    except Exception:
        return None


def _invoices(file_url):
    rows = _file_rows(file_url)
    head_at = next((i for i, r in enumerate(rows[:15]) if "Inv No" in [_s(c) for c in r]), None)
    if head_at is None:
        frappe.throw(_("The sheet needs the columns: {0}").format(", ".join(HEADERS)))
    head = [_s(c).lower() for c in rows[head_at]]

    def col(name):
        return head.index(name.lower()) if name.lower() in head else None

    c = {h: col(h) for h in HEADERS}
    if c[PARTY] is None:
        c[PARTY] = col("Party Name")
    out = {}
    for r in rows[head_at + 1:]:
        get = lambda h: r[c[h]] if c[h] is not None and c[h] < len(r) else None
        inv = _s(get("Inv No"))
        if not inv:
            continue
        doc = out.setdefault(inv, {"inv_no": inv, "date": None, "ref": "", "party": "", "lines": []})
        doc["date"] = doc["date"] or _date(get("Educational"))
        doc["ref"] = doc["ref"] or _s(get("Ref No."))
        doc["party"] = doc["party"] or _s(get(PARTY))
        qty, rate = flt(get("Qty")), flt(get("Rate"))
        if not rate and qty and flt(get("Amount")):
            rate = flt(get("Amount")) / qty
        doc["lines"].append({"sno": cint(flt(_s(get("S. No.")) or 0)), "item": _s(get("Stock Item Name")),
                             "alias": _s(get("Alias")), "qty": qty, "rate": rate})
    for doc in out.values():
        doc["lines"].sort(key=lambda l: l["sno"])
    return list(out.values())


def _item(name, alias):
    for key in (name, alias):
        if not key:
            continue
        hit = (frappe.db.get_value("Item", {"name": key}, "name")
               or frappe.db.get_value("Item", {"item_name": key}, "name")
               or frappe.db.get_value("Item Alias", {"alias_name": key, "parenttype": "Item"}, "parent"))
        if hit:
            return hit
    return None


def _customer(name):
    if not name:
        return None
    return frappe.db.get_value("Customer", {"customer_name": name}, "name") or (
        name if frappe.db.exists("Customer", name) else None)


def _company():
    # the login's store (its Company User Permission), else its default company, else the site default
    from sarkarneel531_erp.vibe_parts.company_stores import user_company

    company = user_company()
    if not company:
        frappe.throw(_("No company found for your login. Ask the admin to give it a store."))
    return company


def _check(file_url):
    company = _company()
    invoices = _invoices(file_url)
    for doc in invoices:
        doc["problems"], doc["status"] = [], "ok"
        doc["total"] = sum(l["qty"] * l["rate"] for l in doc["lines"])
        doc["customer"] = _customer(doc["party"])
        if (frappe.db.exists(DT, {"custom_import_no": doc["inv_no"], "company": company, "docstatus": ["!=", 2]})
                or frappe.db.exists(DT, {"name": doc["inv_no"], "company": company, "docstatus": ["!=", 2]})):
            doc["status"] = "skip"
            doc["problems"].append(_("already imported"))
            continue
        if not doc["party"]:
            doc["problems"].append(_("no customer name"))
        elif not doc["customer"]:
            doc["new_customer"] = 1
        if not doc["date"]:
            doc["problems"].append(_("no date"))
        for l in doc["lines"]:
            l["item_code"] = _item(l["item"], l["alias"])
            if not l["item_code"]:
                doc["problems"].append(_("unknown item {0}").format(l["item"] or l["alias"] or "?"))
            if l["qty"] <= 0:
                doc["problems"].append(_("line {0}: no quantity").format(l["sno"]))
        if doc["problems"]:
            doc["status"] = "error"
    return company, invoices


def _jsonable(invoices):
    for doc in invoices:
        doc["date"] = str(doc["date"]) if doc["date"] else ""
    return invoices


@frappe.whitelist(methods=["POST"])
def preview(file_url: str):
    frappe.has_permission(DT, "create", throw=True)
    company, invoices = _check(file_url)
    return {"company": company, "invoices": _jsonable(invoices)}


@frappe.whitelist(methods=["POST"])
def run_import(file_url: str, submit=0):
    frappe.has_permission(DT, "create", throw=True)
    company, invoices = _check(file_url)
    made, skipped, failed = [], [], []
    for doc in invoices:
        if doc["status"] == "skip":
            skipped.append(doc["inv_no"])
            continue
        if doc["status"] == "error":
            failed.append({"inv_no": doc["inv_no"], "error": "; ".join(doc["problems"])})
            continue
        frappe.db.savepoint("sales_xls")
        try:
            customer = doc["customer"]
            if not customer:
                from sarkarneel531_erp.vibe_parts.inter_store import ensure_party
                from sarkarneel531_erp.vibe_parts.company_stores import store_name

                customer = ensure_party("Customer", doc["party"], store_name(company) or "")
            billed = frappe.get_meta(f"{DT} Item").has_field("custom_billed_as")
            si = frappe.get_doc({
                "doctype": DT, "company": company, "customer": customer, "posting_date": doc["date"],
                "set_posting_time": 1, "po_no": doc["ref"] or None, "custom_import_no": doc["inv_no"],
                "items": [{"item_code": l["item_code"], "qty": l["qty"], "rate": l["rate"],
                           **({"custom_billed_as": l["alias"][:140]} if billed and l["alias"] else {})}
                          for l in doc["lines"]],
            })
            si.insert()
            changed = False
            for row, l in zip(si.items, doc["lines"]):  # keep the sheet's rate even if a price rule changed it
                if flt(row.rate) != flt(l["rate"]):
                    row.rate, changed = l["rate"], True
            if changed:
                si.save()
            if cint(submit):
                si.submit()
            made.append(si.name)
        except Exception as e:
            frappe.db.rollback(save_point="sales_xls")
            frappe.clear_last_message()
            failed.append({"inv_no": doc["inv_no"], "error": str(e)[:300]})
    return {"made": made, "skipped": skipped, "failed": failed}


# ---------- export ----------

def _export_rows(filters=None, names=None):
    filters = json.loads(filters) if isinstance(filters, str) and filters else (filters or [])
    names = json.loads(names) if isinstance(names, str) and names else (names or [])
    if isinstance(filters, dict):
        filters = [[DT, k, "=", v] if not isinstance(v, (list, tuple)) else [DT, k, *v] for k, v in filters.items()]
    filters = list(filters) + [[DT, "docstatus", "!=", 2]]
    if names:
        filters.append([DT, "name", "in", names])
    docs = frappe.get_list(DT, filters=filters, fields=["name", "posting_date", "po_no", "customer", "customer_name"],
                           order_by="posting_date asc, name asc", limit_page_length=0)
    if not docs:
        return []
    has_billed = frappe.get_meta(f"{DT} Item").has_field("custom_billed_as")
    lines = frappe.get_all(f"{DT} Item", filters={"parent": ["in", [d.name for d in docs]], "parenttype": DT},
                           fields=["parent", "idx", "item_code", "item_name", "qty", "rate", "amount"]
                           + (["custom_billed_as"] if has_billed else []),
                           order_by="idx asc")
    by = {}
    for l in lines:
        by.setdefault(l.parent, []).append(l)
    out = []
    for d in docs:
        for l in by.get(d.name, []):
            alias = l.get("custom_billed_as") or frappe.db.get_value(
                "Item Alias", {"parent": l.item_code, "parenttype": "Item"}, "alias_name", order_by="idx asc") or ""
            qty = cint(l.qty) if flt(l.qty).is_integer() else flt(l.qty)
            out.append([str(l.idx), d.name, d.posting_date, d.po_no or "", d.customer_name or d.customer,
                        l.item_code, alias, "", qty, flt(l.rate), flt(l.amount)])
    return out


def build_xlsx(rows):
    from openpyxl import Workbook
    from openpyxl.styles import Font

    wb = Workbook()
    ws = wb.active
    ws.title = SHEET
    ws.append(HEADERS)
    for c in ws[1]:
        c.font = Font(bold=True)
    for r in rows:
        ws.append(r)
        ws.cell(row=ws.max_row, column=3).number_format = "DD-MM-YYYY"
    for i, w in enumerate([7, 22, 12, 14, 28, 34, 34, 9, 8, 10, 12], 1):
        ws.column_dimensions[chr(64 + i)].width = w
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


@frappe.whitelist(methods=["GET", "POST"])
def export(filters=None, names=None):
    frappe.has_permission(DT, "read", throw=True)
    data = build_xlsx(_export_rows(filters, names))
    frappe.local.response.filename = f"sales_register_{frappe.utils.today()}.xlsx"
    frappe.local.response.filecontent = data
    frappe.local.response.type = "binary"
