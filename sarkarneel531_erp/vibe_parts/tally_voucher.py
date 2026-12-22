"""Tally's Payment (F5) and Receive (F6) vouchers, kept in the books as Payment Entries.

The voucher screen (public/js/vibe_journal_ledger.js) has the cash / bank Account at the top and many Particulars lines. On
Accept each line becomes one Payment Entry, all of them carrying the same voucher number (PV-00001 for a payment, RV-00001
for a receipt), so the voucher shows in the Payment Entry list:
- a customer or supplier line: Pay / Receive with that party (a supplier paid or a customer receiving money clears their
  oldest invoices first: payment_fifo.py);
- any other ledger (an expense, an income, a loan account...): an Internal Transfer between it and the cash / bank account.
All the entries are made in one go: if one fails, none is kept."""

import frappe
from frappe import _
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.model.naming import make_autoname
from frappe.utils import flt, getdate, nowdate

VOUCHER = "custom_voucher_no"
VTYPE = "custom_voucher_type"
SERIES = {"Payment": "PV-.#####", "Receive": "RV-.#####"}
# a Payment Entry made outside the voucher screen (its form, an invoice's Create > Payment, Store Transaction...) gets its
# number the same way: Pay = PV, Receive = RV, an Internal Transfer by which side the cash / bank is on (money out of
# cash / bank = PV, into it = RV, cash <-> bank or neither = CV, a contra)
NUMBERED = dict(SERIES, Contra="CV-.#####")
PREFIX = {"PV-": "Payment", "RV-": "Receive", "CV-": "Contra"}


def setup():
    create_custom_fields({"Payment Entry": [
        {"fieldname": VOUCHER, "label": "Voucher No", "fieldtype": "Data", "insert_after": "naming_series",
         "read_only": 1, "in_list_view": 1, "in_standard_filter": 1, "search_index": 1, "no_copy": 1,
         "description": "The voucher number: PV- for a payment, RV- for a receipt, CV- for cash / bank to cash / bank"},
        {"fieldname": VTYPE, "label": "Voucher Type", "fieldtype": "Select", "options": "\nPayment\nReceive\nContra",
         "insert_after": VOUCHER, "read_only": 1, "in_list_view": 1, "in_standard_filter": 1, "no_copy": 1,
         "description": "Payment (money out), Receive (money in) or Contra (cash / bank to cash / bank)"},
    ]}, update=True)
    # the Paid Amount shows as a list column too
    from frappe.custom.doctype.property_setter.property_setter import make_property_setter
    make_property_setter("Payment Entry", "paid_amount", "in_list_view", 1, "Check", validate_fields_for_doctype=False)
    # list columns: Paid Amount beside the Voucher No
    fields = [{"fieldname": f} for f in ("status_field", VOUCHER, "paid_amount", VTYPE, "custom_store_txn_status", "payment_type", "posting_date",
                                         "paid_from", "paid_to")]
    lvs = frappe.get_doc("List View Settings", "Payment Entry") if frappe.db.exists("List View Settings", "Payment Entry") \
        else frappe.new_doc("List View Settings")
    lvs.name = "Payment Entry"
    lvs.fields = frappe.as_json(fields)
    lvs.flags.ignore_permissions = True
    lvs.save() if not lvs.is_new() else lvs.insert(set_name="Payment Entry")
    # number the entries made before every entry got one, oldest first (runs once: only the empty ones)
    for row in frappe.get_all("Payment Entry", filters=[[VOUCHER, "is", "not set"]],
                              fields=["name", "payment_type", "paid_from", "paid_to", "amended_from"],
                              order_by="posting_date asc, creation asc"):
        no = _number(frappe._dict(row))
        frappe.db.set_value("Payment Entry", row.name, {VOUCHER: no, VTYPE: PREFIX[no[:3]]}, update_modified=False)
    # fill the Voucher Type on entries made before it existed
    frappe.db.sql(f"""update `tabPayment Entry` set {VTYPE} = case
            when {VOUCHER} like 'PV-%%' then 'Payment' when {VOUCHER} like 'RV-%%' then 'Receive'
            when {VOUCHER} like 'CV-%%' then 'Contra'
            when payment_type = 'Pay' then 'Payment' when payment_type = 'Receive' then 'Receive' end
        where ifnull({VTYPE}, '') = ''""")


def _kind(doc):
    """Payment, Receive or Contra, from the entry's payment type (and for an Internal Transfer, its two accounts)."""
    if doc.get("payment_type") in ("Pay", "Receive"):
        return "Payment" if doc.payment_type == "Pay" else "Receive"
    cash = lambda acc: bool(acc) and frappe.get_cached_value("Account", acc, "account_type") in ("Cash", "Bank")
    out_, in_ = cash(doc.get("paid_from")), cash(doc.get("paid_to"))
    return "Payment" if out_ and not in_ else "Receive" if in_ and not out_ else "Contra"


def _number(doc):
    """The voucher number for an entry that has none: an amendment keeps the cancelled entry's number (if it is still
    the same kind), anything else takes the next number of its series."""
    kind = _kind(doc)
    if doc.get("amended_from"):
        old = frappe.db.get_value("Payment Entry", doc.amended_from, VOUCHER) or ""
        if PREFIX.get(old[:3]) == kind:
            return old
    return make_autoname(NUMBERED[kind])


def set_number(doc, method=None):
    """Payment Entry before_insert (and before_validate, for an older draft that has none): every entry gets a voucher
    number, however it was made. A number already there (the voucher screen's shared one) is never changed."""
    if not doc.get(VOUCHER):
        doc.set(VOUCHER, _number(doc))


def set_type(doc, method=None):
    """Payment Entry before_validate: Voucher Type from the voucher number, else from Pay / Receive."""
    no = doc.get(VOUCHER) or ""
    doc.set(VTYPE, PREFIX.get(no[:3]) or {"Pay": "Payment", "Receive": "Receive"}.get(doc.payment_type) or "")


@frappe.whitelist(methods=["POST"])
def post(doc):
    """doc: the voucher screen's document (mode, company, posting date, Account, lines). Returns the voucher number and
    the Payment Entries made."""
    from sarkarneel531_erp.vibe_parts.company_stores import store_of
    from sarkarneel531_erp.vibe_parts.journal_ledger import CASH, CASH_LINE, KIND, LEDGER, MODE, _resolve

    doc = frappe._dict(frappe.parse_json(doc))
    mode = doc.get(MODE)
    if mode not in SERIES:
        frappe.throw(_("Not a Payment or Receive voucher."))
    company, cash = doc.get("company"), doc.get(CASH)
    if not company or not cash:
        frappe.throw(_("Choose the cash or bank Account."), title=_("Account missing"))
    account_type, cash_company = frappe.db.get_value("Account", cash, ["account_type", "company"]) or (None, None)
    if account_type not in ("Cash", "Bank") or cash_company != company:
        frappe.throw(_("{0} is not a cash or bank account of {1}.").format(frappe.bold(cash), company))
    if not frappe.has_permission("Payment Entry", "create"):
        frappe.throw(_("You cannot make payment entries."), frappe.PermissionError)

    lines = []
    for row in doc.get("accounts") or []:
        row = frappe._dict(row)
        if row.get(CASH_LINE):
            continue
        amount = flt(row.get("debit_in_account_currency")) if mode == "Payment" else flt(row.get("credit_in_account_currency"))
        amount = amount or flt(row.get("debit_in_account_currency")) or flt(row.get("credit_in_account_currency"))
        name = row.get(LEDGER) or row.get("party") or row.get("account")
        if not name and not amount:
            continue  # the empty line Enter left at the end
        if not name:
            frappe.throw(_("Line {0}: choose a ledger.").format(row.get("idx")))
        if amount <= 0:
            frappe.throw(_("Line {0}: {1} has no amount.").format(row.get("idx"), frappe.bold(name)))
        party_type, party, account = _resolve(name, row.get(KIND), company)
        if not account:
            frappe.throw(_("Line {0}: {1} is not a customer, supplier or account.").format(row.get("idx"), frappe.bold(name)))
        if party and not frappe.has_permission(party_type, "read", doc=party):
            frappe.throw(_("You cannot use {0}.").format(name), frappe.PermissionError)
        if account == cash:
            frappe.throw(_("Line {0}: the Account itself cannot be a line.").format(row.get("idx")))
        lines.append((party_type, party, account, amount))
    if not lines:
        frappe.throw(_("Enter at least one line with an amount."))

    voucher = make_autoname(SERIES[mode])
    date = getdate(doc.get("posting_date") or nowdate())
    store_cc = store_of(company)
    if store_cc and not frappe.db.exists("Cost Center", store_cc):
        store_cc = None
    can_submit = frappe.has_permission("Payment Entry", "submit")
    made = []
    for party_type, party, account, amount in lines:
        pe = frappe.new_doc("Payment Entry")
        pe.update({
            "company": company, "posting_date": date, VOUCHER: voucher, VTYPE: mode,
            "paid_amount": amount, "received_amount": amount, "source_exchange_rate": 1, "target_exchange_rate": 1,
            "reference_no": voucher, "reference_date": date,  # a bank account needs them
            "remarks": _("{0} voucher {1}").format(_(mode), voucher),
        })
        if store_cc:
            pe.cost_center = store_cc
        if party:
            pe.update({"payment_type": "Pay" if mode == "Payment" else "Receive", "party_type": party_type, "party": party,
                       "party_account": account})
            pe.paid_from, pe.paid_to = (cash, account) if mode == "Payment" else (account, cash)
        else:
            pe.payment_type = "Internal Transfer"
            pe.paid_from, pe.paid_to = (cash, account) if mode == "Payment" else (account, cash)
        pe.insert()
        if can_submit:
            pe.submit()
        made.append(pe.name)
    return {"voucher": voucher, "entries": made, "submitted": can_submit}
