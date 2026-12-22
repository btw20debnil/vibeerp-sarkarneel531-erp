"""Journal Entry like Tally: each line has one Ledger box. A customer, a supplier or an account is picked by its name; the
line's party type, party and account (the party's receivable / payable account) are filled in from it, and its cost centre
is the store's own. The Account, Party Type, Party and Cost Centre columns are hidden (setup). The amount that balances the
entry is put on each new line by ERPNext itself (journal_entry.js accounts_add). Safe to run again."""
import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

from sarkarneel531_erp.vibe_parts.setters import make_property_setter

DT = "Journal Entry Account"
LEDGER = "custom_ledger"
KIND = "custom_ledger_type"
KINDS = ("Customer", "Supplier", "Account")


def setup():
    create_custom_fields({DT: [
        {"fieldname": LEDGER, "label": "Ledger", "fieldtype": "Autocomplete", "insert_after": "account", "in_list_view": 1,
         "columns": 4, "description": "A customer, supplier or account"},
        {"fieldname": KIND, "label": "Ledger type", "fieldtype": "Select", "options": "\n" + "\n".join(KINDS),
         "insert_after": LEDGER, "read_only": 1, "hidden": 1},
    ]}, update=True)
    for field in ("account", "party_type", "party", "cost_center"):
        make_property_setter(DT, field, "in_list_view", "0", "Check", validate_fields_for_doctype=False)
    for field, width in (("debit_in_account_currency", 3), ("credit_in_account_currency", 3)):
        make_property_setter(DT, field, "columns", str(width), "Int", validate_fields_for_doctype=False)
    # a line is complete with its ledger: the account behind it is filled in, so it is not asked for on the screen
    make_property_setter(DT, "account", "reqd", "0", "Check", validate_fields_for_doctype=False)
    frappe.clear_cache(doctype=DT)


@frappe.whitelist(methods=["GET", "POST"])
def search(txt: str = "", company: str | None = None, everything: int = 0):
    """Customers, suppliers and accounts whose name contains the text (only those the login may see). With everything=1
    all of them (the box then filters on the screen as you type)."""
    txt = (txt or "").strip()
    like = f"%{txt}%"
    cap = 0 if frappe.utils.cint(everything) else None
    out = []
    if frappe.has_permission("Customer", "read"):
        out += [{"value": n, "label": n, "description": "Customer", "kind": "Customer"}
                for n in frappe.get_list("Customer", filters={"disabled": 0, "customer_name": ["like", like]}, pluck="name", limit=cap if cap is not None else 15)]
    if frappe.has_permission("Supplier", "read"):
        out += [{"value": n, "label": n, "description": "Supplier", "kind": "Supplier"}
                for n in frappe.get_list("Supplier", filters={"disabled": 0, "supplier_name": ["like", like]}, pluck="name", limit=cap if cap is not None else 15)]
    if frappe.has_permission("Account", "read"):
        filters = {"is_group": 0, "disabled": 0, "account_type": ["not in", ["Receivable", "Payable"]],
                   "account_name": ["like", like]}
        if company:
            filters["company"] = company
        out += [{"value": a.name, "label": a.account_name, "description": "Account" + (f" · {a.root_type}" if a.root_type else ""),
                 "kind": "Account"}
                for a in frappe.get_list("Account", filters=filters, fields=["name", "account_name", "root_type"], limit=cap if cap is not None else 20)]
    if cap == 0:
        # the whole list in A-Z order, as Tally's List of Ledger Accounts
        out.sort(key=lambda r: (r["label"] or "").lower())
    return out


@frappe.whitelist(methods=["GET", "POST"])
def balances(keys, company: str):
    """Balance of each ledger in the company now (debit positive). keys: ["Customer::name", "Supplier::name",
    "Account::name"]. Only ledgers the login may see; others are left out."""
    keys = frappe.parse_json(keys) if isinstance(keys, str) else (keys or [])
    gle = frappe.qb.DocType("GL Entry")
    from frappe.query_builder.functions import Sum

    out = {}
    for key in keys[:100]:
        kind, _, name = str(key).partition("::")
        if not name or kind not in KINDS:
            continue
        q = (frappe.qb.from_(gle).select(Sum(gle.debit) - Sum(gle.credit))
             .where((gle.company == company) & (gle.is_cancelled == 0)))
        if kind == "Account":
            if frappe.db.get_value("Account", name, "company") != company or not frappe.has_permission("Account", "read", doc=name):
                continue
            q = q.where(gle.account == name)
        else:
            if not frappe.db.exists(kind, name) or not frappe.has_permission(kind, "read", doc=name):
                continue
            q = q.where((gle.party_type == kind) & (gle.party == name))
        out[key] = frappe.utils.flt((q.run() or [[0]])[0][0])
    return out


def _resolve(name, kind, company):
    """(party_type, party, account) for a ledger."""
    kinds = [kind] if kind in KINDS else list(KINDS)
    for k in kinds:
        if k in ("Customer", "Supplier") and frappe.db.exists(k, name):
            from erpnext.accounts.party import get_party_account

            return k, name, get_party_account(k, name, company)
        if k == "Account" and frappe.db.exists("Account", name):
            return None, None, name
    return None, None, None


@frappe.whitelist(methods=["GET", "POST"])
def resolve(name: str, kind: str | None = None, company: str | None = None):
    party_type, party, account = _resolve(name, kind, company)
    if party and not frappe.has_permission(party_type, "read", doc=party):
        frappe.throw(frappe._("You cannot use {0}.").format(name), frappe.PermissionError)
    return {"party_type": party_type, "party": party, "account": account, "kind": party_type or ("Account" if account else None)}


def fill(doc, method=None):
    """Journal Entry before_validate: each line's party and account follow its Ledger; an old line shows its party or
    account as its Ledger. The cost centre is the store's own when the line has none."""
    from sarkarneel531_erp.vibe_parts.company_stores import store_of

    store_cc = store_of(doc.company) if doc.company else None
    if store_cc and not frappe.db.exists("Cost Center", store_cc):
        store_cc = None
    main_cc = frappe.get_cached_value("Company", doc.company, "cost_center") if doc.company else None
    # the line Enter adds after the last one stays empty: it is dropped (unless every line is empty)
    rows = doc.get("accounts") or []
    empty = [r for r in rows if not (r.get(LEDGER) or r.get("account") or r.get("party")) and not r.debit_in_account_currency
             and not r.credit_in_account_currency]
    if empty and len(empty) < len(rows):
        doc.set("accounts", [r for r in rows if r not in empty])
        for i, r in enumerate(doc.accounts, 1):
            r.idx = i
    for row in doc.get("accounts") or []:
        if row.get(LEDGER):
            party_type, party, account = _resolve(row.get(LEDGER), row.get(KIND), doc.company)
            if not account:
                frappe.throw(frappe._("Row {0}: {1} is not a customer, supplier or account.").format(row.idx, frappe.bold(row.get(LEDGER))),
                             title=frappe._("Unknown ledger"))
            row.account = account
            row.party_type, row.party = party_type, party
            row.set(KIND, party_type or "Account")
        elif row.get("party"):
            row.set(LEDGER, row.party)
            row.set(KIND, row.party_type)
        elif row.get("account"):
            row.set(LEDGER, row.account)
            row.set(KIND, "Account")
        if store_cc and row.get("cost_center") in (None, "", main_cc):
            row.cost_center = store_cc
