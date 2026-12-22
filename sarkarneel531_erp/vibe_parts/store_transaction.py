"""Store Transaction: a branch store sends money to the head store, and the head store receives it, as two Payment Entries.

On the Payment Entry list a store user presses "Store Transaction":
- a branch store (RG Shop-1, RG Panel) picks the cash / bank account the money leaves, an amount and a date. This makes and
  submits a Pay entry to the head store as a Supplier ("RG Spare"): Dr Creditors (RG Spare), Cr the store's cash / bank. The
  usual FIFO (payment_fifo.py) settles this store's oldest purchase invoices from the head. The entry waits as "Pending".
  At the same time a DRAFT Receive entry is made in the head store's books from the store as a Customer ("RG Shop-1", the
  amount sent, into the head's cash or its bank when the money went by bank), so the head store sees in its Payment Entry
  list which store sent how much.
- the head store submits that draft (from its form, or Store Transaction > Receive, where it may change the amount and the
  account that got the money): Dr head cash / bank, Cr Debtors (RG Shop-1). FIFO settles the head's oldest sales invoices.
The two entries point at each other (custom_store_txn_link) and the sender's entry turns "Received". The head cannot be
cancelled under: the sender's entry cannot be cancelled once received (cancelling it before removes the draft), and
cancelling the receipt makes it Pending again with a new draft.
No store name is written here: names come from the company's Store name (company_stores.py)."""

import frappe
from frappe import _
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.utils import flt, getdate, nowdate

from sarkarneel531_erp.vibe_parts.company_stores import head_company, store_name, store_of, user_company

STATUS = "custom_store_txn_status"
LINK = "custom_store_txn_link"


def setup():
    create_custom_fields({"Payment Entry": [
        {"fieldname": STATUS, "label": "Store Transaction", "fieldtype": "Select", "options": "\nPending\nReceived",
         "insert_after": "payment_type", "read_only": 1, "no_copy": 1, "allow_on_submit": 1,
         "description": "Money sent between stores: Pending until the head store receives it"},
        {"fieldname": LINK, "label": "Store Transaction Entry", "fieldtype": "Data", "insert_after": STATUS,
         "read_only": 1, "no_copy": 1, "allow_on_submit": 1, "description": "The other store's Payment Entry"},
    ]}, update=True)
    frappe.clear_cache(doctype="Payment Entry")


def _cash_bank_accounts(company):
    return frappe.get_all("Account", filters={"company": company, "is_group": 0, "disabled": 0,
                                              "account_type": ["in", ["Cash", "Bank"]]},
                          fields=["name", "account_type"], order_by="account_type, name")


def _check_account(account, company):
    kind, acc_company = frappe.db.get_value("Account", account, ["account_type", "company"]) or (None, None)
    if kind not in ("Cash", "Bank") or acc_company != company:
        frappe.throw(_("{0} is not a cash or bank account of {1}.").format(frappe.bold(account), company))
    return kind


def _as_admin(fn):
    """Run fn as Administrator (a store user cannot read the other company's party or accounts), owner kept."""
    user = frappe.session.user
    frappe.set_user("Administrator")
    try:
        return fn()
    finally:
        frappe.set_user(user)


def _cost_centre(company):
    cc = store_of(company)
    return cc if cc and frappe.db.exists("Cost Center", cc) else None


def _make(values, user, submit=True):
    pe = frappe.new_doc("Payment Entry")
    pe.update(values)
    pe.flags.ignore_permissions = True
    pe.insert()
    if submit:
        pe.submit()
    if user and user != "Administrator":
        frappe.db.set_value("Payment Entry", pe.name, "owner", user, update_modified=False)
    return pe


@frappe.whitelist()
def info():
    """What the button needs: the caller's company, role, store names and its cash / bank accounts."""
    company, head = user_company(), head_company()
    if not company or not head:
        return {"mode": None}
    mode = "receive" if company == head else "send"
    accounts = _cash_bank_accounts(company)
    first = lambda kind: next((a.name for a in accounts if a.account_type == kind), None)  # noqa: E731
    default_cash = frappe.db.get_value("Company", company, "default_cash_account") or first("Cash")
    default_bank = frappe.db.get_value("Company", company, "default_bank_account") or first("Bank")
    return {"mode": mode, "company": company, "head": head, "head_store": store_name(head), "store": store_name(company),
            "accounts": accounts, "default_cash": default_cash, "default_bank": default_bank,
            "pending": pending() if mode == "receive" else []}


def _caller_company():
    company, head = user_company(), head_company()
    if not company or not head:
        frappe.throw(_("Your login has no store company."))
    return company, head


def _make_draft(src_name):
    """The head store's draft receipt for a store payment (run as Administrator). Returns its name, or None."""
    head = head_company()
    src = frappe.db.get_value("Payment Entry", src_name, ["name", "company", "paid_amount", "paid_from", "reference_no",
                                                          "posting_date"], as_dict=True)
    customer = store_name(src.company) if src else None
    receivable = frappe.get_cached_value("Company", head, "default_receivable_account") if head else None
    if not src or not customer or not receivable:
        return None
    if not frappe.db.exists("Customer", customer):
        doc = {"doctype": "Customer", "customer_name": customer, "customer_group": frappe.db.get_single_value(
            "Selling Settings", "customer_group") or frappe.db.get_value("Customer Group", {"is_group": 0}, "name"),
            "territory": frappe.db.get_single_value("Selling Settings", "territory") or "All Territories"}
        if frappe.get_meta("Customer").has_field("custom_customer_store"):
            doc["custom_customer_store"] = store_name(head)
        frappe.get_doc(doc).insert(ignore_permissions=True)
    by_bank = frappe.db.get_value("Account", src.paid_from, "account_type") == "Bank"
    accounts = _cash_bank_accounts(head)
    first = lambda kind: next((a.name for a in accounts if a.account_type == kind), None)  # noqa: E731
    paid_to = (frappe.db.get_value("Company", head, "default_bank_account") or first("Bank")) if by_bank else None
    paid_to = paid_to or frappe.db.get_value("Company", head, "default_cash_account") or first("Cash")
    if not paid_to:
        return None
    values = {"company": head, "payment_type": "Receive", "party_type": "Customer", "party": customer,
              "party_account": receivable, "paid_from": receivable, "paid_to": paid_to, "posting_date": src.posting_date,
              "paid_amount": flt(src.paid_amount), "received_amount": flt(src.paid_amount), "source_exchange_rate": 1,
              "target_exchange_rate": 1, "reference_no": src.reference_no or src.name, "reference_date": src.posting_date,
              STATUS: "Pending", LINK: src.name,
              "remarks": _("Sent by {0} ({1}): {2} by {3}").format(customer, src.name, flt(src.paid_amount),
                                                                   _("bank") if by_bank else _("cash"))}
    cc = _cost_centre(head)
    if cc:
        values["cost_center"] = cc
    draft = _make(values, None, submit=False)
    frappe.db.set_value("Payment Entry", src.name, LINK, draft.name, update_modified=False)
    return draft.name


@frappe.whitelist()
def pending():
    """The head store's draft receipts waiting for store payments. Only the head store's login may see them."""
    company, head = _caller_company()
    if company != head:
        frappe.throw(_("Only {0} can receive store payments.").format(store_name(head)), frappe.PermissionError)
    rows = frappe.get_all("Payment Entry", filters={STATUS: "Pending", "docstatus": 0, "company": head,
                                                    "party_type": "Customer", LINK: ["is", "set"]},
                          fields=["name", "party", "posting_date", "paid_amount", "paid_to", "reference_no", LINK],
                          order_by="posting_date, creation")
    for r in rows:
        r.store = r.party
        src_from = frappe.db.get_value("Payment Entry", r.get(LINK), "paid_from")
        r.via = frappe.db.get_value("Account", src_from, "account_type") if src_from else None
    return rows


@frappe.whitelist(methods=["POST"])
def send(amount, paid_from, posting_date=None, reference_no=None):
    """A branch store sends money to the head store. Returns the Payment Entry made."""
    company, head = _caller_company()
    if company == head:
        frappe.throw(_("{0} is the head store: use Receive from stores.").format(store_name(head)))
    amount = flt(amount)
    if amount <= 0:
        frappe.throw(_("Enter an amount."))
    kind = _check_account(paid_from, company)
    reference_no = (reference_no or "").strip()
    if kind == "Bank" and not reference_no:
        frappe.throw(_("Enter the Reference No for a bank payment."), title=_("Reference missing"))
    date = getdate(posting_date or nowdate())
    supplier = store_name(head)
    if not supplier:
        frappe.throw(_("The head company has no Store name."))
    payable = frappe.get_cached_value("Company", company, "default_payable_account")
    if not payable:
        frappe.throw(_("{0} has no default payable account.").format(company))
    user = frappe.session.user

    def go():
        if not frappe.db.exists("Supplier", supplier):
            frappe.get_doc({"doctype": "Supplier", "supplier_name": supplier, "supplier_group": frappe.db.get_single_value(
                "Buying Settings", "supplier_group") or frappe.db.get_value("Supplier Group", {"is_group": 0}, "name")}).insert()
        cc = _cost_centre(company)
        values = {"company": company, "payment_type": "Pay", "party_type": "Supplier", "party": supplier,
                  "party_account": payable, "paid_from": paid_from, "paid_to": payable, "posting_date": date,
                  "paid_amount": amount, "received_amount": amount, "source_exchange_rate": 1, "target_exchange_rate": 1,
                  "reference_no": reference_no or None, "reference_date": date if reference_no else None, STATUS: "Pending",
                  "remarks": _("Sent to {0}").format(supplier)}
        if cc:
            values["cost_center"] = cc
        pe = _make(values, user)
        draft = _make_draft(pe.name)
        return pe, draft

    pe, draft = _as_admin(go)
    return {"name": pe.name, "amount": amount, "draft": draft}


@frappe.whitelist(methods=["POST"])
def receive(payment_entry, paid_to, amount=None):
    """The head store submits a draft receipt, with the account that got the money and the amount (may be changed)."""
    company, head = _caller_company()
    if company != head:
        frappe.throw(_("Only {0} can receive store payments.").format(store_name(head)), frappe.PermissionError)
    _check_account(paid_to, head)
    user = frappe.session.user

    def go():
        pe = frappe.get_doc("Payment Entry", payment_entry, for_update=True)
        if pe.docstatus != 0 or pe.company != head or pe.get(STATUS) != "Pending" or not pe.get(LINK):
            frappe.throw(_("{0} is not waiting to be received.").format(payment_entry))
        amt = flt(amount) or flt(pe.paid_amount)
        if amt <= 0:
            frappe.throw(_("Enter an amount."))
        pe.paid_to = paid_to
        pe.paid_amount = pe.received_amount = amt
        pe.posting_date = getdate(nowdate())
        pe.flags.ignore_permissions = True
        pe.save()
        pe.submit()
        frappe.db.set_value("Payment Entry", pe.name, "owner", user, update_modified=False)
        return pe

    pe = _as_admin(go)
    return {"name": pe.name, "amount": pe.paid_amount}


def on_submit(doc, method=None):
    """The head store's draft receipt is submitted (from Store Transaction or its own form): mark both Received."""
    link = doc.get(LINK)
    if doc.get("party_type") == "Customer" and doc.get(STATUS) == "Pending" and link:
        doc.db_set(STATUS, "Received", update_modified=False)
        frappe.db.set_value("Payment Entry", link, {STATUS: "Received", LINK: doc.name}, update_modified=False)


def before_cancel(doc, method=None):
    """The store's own entry cannot be cancelled once the head has received it."""
    if doc.get(STATUS) == "Received" and doc.get("party_type") == "Supplier":
        head = head_company()
        frappe.throw(_("{0} has already received it, ask them to cancel first").format(store_name(head) or head))


def on_cancel(doc, method=None):
    """Store's entry cancelled before it was received: remove the head's draft. The head's receipt cancelled: the store's
    payment is Pending again, with a new draft."""
    link = doc.get(LINK)
    if not link or not frappe.db.exists("Payment Entry", link):
        return
    if doc.get("party_type") == "Supplier":
        if frappe.db.get_value("Payment Entry", link, "docstatus") == 0:
            frappe.delete_doc("Payment Entry", link, force=1, ignore_permissions=True)
    elif doc.get("party_type") == "Customer" and doc.get(STATUS) == "Received":
        frappe.db.set_value("Payment Entry", link, {STATUS: "Pending", LINK: ""}, update_modified=False)
        _as_admin(lambda: _make_draft(link))
