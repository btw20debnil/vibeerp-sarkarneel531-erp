"""Store Transaction: any store sends money to any other store, and the other store receives it, as two Payment Entries.

On the Payment Entry list the "Store Transaction" button has two choices:
- Send money: pick the store to pay, the amount, the date and the cash / bank account the money leaves. This makes and
  submits a Pay entry in the sender's books. At the same time a DRAFT Receive entry is made in the other store's books (the
  amount sent, into its cash, or its bank when the money went by bank), so the receiving store sees in its Payment Entry list
  which store sent how much.
- Receive money: a ticked list of the store's drafts waiting to be received (store, date, amount, cash or bank, reference),
  like Accept from Store. Tick the ones that came in, say which of its own cash / bank accounts got the money and each is
  submitted as its own entry at the amount sent (receive_many, all or none). receive() still takes one draft and an amount.
  The draft may also be submitted from its own form.
Each store stands in another store's books as ONE party, the same one the other inter-store entries use (inter_store.py):
in RG Spare a Branch (RG Panel) is a Supplier and RG Shop-1 a Customer; in a Branch RG Spare is a Customer; in RG Shop-1
RG Spare is a Supplier; between two stores that are neither head nor branch of each other, a Customer. A payment to or
from a supplier or a customer posts on that party's own account, so balances never split across two parties. FIFO
(payment_fifo.py) settles the oldest invoices where it applies (paying a supplier, receiving from a customer).
Every send is its own pair of entries: two stores sending to each other at the same moment never touch each other's
entries, and receiving locks the one draft being received, so the same money cannot be received twice.
The sender's entry cannot be cancelled once received (cancelling it before removes the draft); cancelling the receipt makes
it In Transit again with a new draft. No store name is written here: names come from the company's Store name."""

import frappe
from frappe import _
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.utils import flt, getdate, nowdate

from sarkarneel531_erp.vibe_parts.company_stores import head_company, store_name, store_of, user_company

STATUS = "custom_store_txn_status"
LINK = "custom_store_txn_link"
IN_TRANSIT, DONE = "In Transit", "Submitted"  # sent and not yet received / received by the other store


def setup():
    create_custom_fields({"Payment Entry": [
        {"fieldname": STATUS, "label": "Store Transaction", "fieldtype": "Select", "options": "\nIn Transit\nSubmitted", "in_list_view": 1, "in_standard_filter": 1,
         "insert_after": "payment_type", "read_only": 1, "no_copy": 1, "allow_on_submit": 1,
         "description": "Money sent between stores: In Transit until the other store receives it, then Submitted"},
        {"fieldname": LINK, "label": "Store Transaction Entry", "fieldtype": "Data", "insert_after": STATUS,
         "read_only": 1, "no_copy": 1, "allow_on_submit": 1, "description": "The other store's Payment Entry"},
    ]}, update=True)
    # the words used before
    frappe.db.sql(f"update `tabPayment Entry` set {STATUS} = %s where {STATUS} = 'Pending'", IN_TRANSIT)
    frappe.db.sql(f"update `tabPayment Entry` set {STATUS} = %s where {STATUS} = 'Received'", DONE)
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


def _stores():
    return frappe.get_all("Company", filters={"custom_store_name": ["is", "set"]}, fields=["name", "custom_store_name"],
                          order_by="name")


def _company_of(store):
    return frappe.db.get_value("Company", {"custom_store_name": store}, "name")


def _party(company, other):
    """(account, party_type, party) for `other`'s store in `company`'s books: one party per store (see the docstring)."""
    from sarkarneel531_erp.vibe_parts.company_stores import BRANCH, HEAD, ROLE_FIELD
    from sarkarneel531_erp.vibe_parts.inter_store import ensure_party, store_party

    roles = {c: frappe.db.get_value("Company", c, ROLE_FIELD) for c in (company, other)}
    if {roles[company], roles[other]} == {HEAD, BRANCH}:
        return store_party(company, other)
    party_type = "Supplier" if roles[other] == HEAD else "Customer"
    account = frappe.get_cached_value("Company", company, "default_payable_account" if party_type == "Supplier"
                                      else "default_receivable_account")
    party = store_name(other)
    if not account or not party:
        frappe.throw(_("{0} has no default receivable / payable account, or {1} has no Store name.").format(company, other))
    return account, party_type, ensure_party(party_type, party, store_name(company))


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
    """What the button needs: the caller's company, the other stores, its cash / bank accounts and waiting receipts."""
    company = user_company()
    if not company or not store_name(company):
        return {"mode": None}
    from sarkarneel531_erp.vibe_parts.no_negative_cash import balance
    accounts = _cash_bank_accounts(company)
    for a in accounts:
        a.balance = balance(a.name)
    first = lambda kind: next((a.name for a in accounts if a.account_type == kind), None)  # noqa: E731
    return {"mode": "both", "company": company, "store": store_name(company),
            "currency": frappe.get_cached_value("Company", company, "default_currency"),
            "stores": [{"company": c.name, "store": c.custom_store_name} for c in _stores() if c.name != company],
            "accounts": accounts,
            "default_cash": frappe.db.get_value("Company", company, "default_cash_account") or first("Cash"),
            "default_bank": frappe.db.get_value("Company", company, "default_bank_account") or first("Bank"),
            "pending": pending()}


def _caller_company():
    company = user_company()
    if not company or not store_name(company):
        frappe.throw(_("Your login has no store company."))
    return company


def _make_draft(src_name, target):
    """The receiving store's draft receipt for a store payment (run as Administrator). Returns its name."""
    src = frappe.db.get_value("Payment Entry", src_name, ["name", "company", "paid_amount", "paid_from", "reference_no",
                                                          "posting_date"], as_dict=True)
    account, party_type, party = _party(target, src.company)
    by_bank = frappe.db.get_value("Account", src.paid_from, "account_type") == "Bank"
    accounts = _cash_bank_accounts(target)
    first = lambda kind: next((a.name for a in accounts if a.account_type == kind), None)  # noqa: E731
    paid_to = (frappe.db.get_value("Company", target, "default_bank_account") or first("Bank")) if by_bank else None
    paid_to = paid_to or frappe.db.get_value("Company", target, "default_cash_account") or first("Cash")
    if not paid_to:
        frappe.throw(_("{0} has no cash or bank account to receive into.").format(target))
    sender = store_name(src.company)
    values = {"company": target, "payment_type": "Receive", "party_type": party_type, "party": party,
              "party_account": account, "paid_from": account, "paid_to": paid_to, "posting_date": src.posting_date,
              "paid_amount": flt(src.paid_amount), "received_amount": flt(src.paid_amount), "source_exchange_rate": 1,
              "target_exchange_rate": 1, "reference_no": src.reference_no or src.name, "reference_date": src.posting_date,
              STATUS: IN_TRANSIT, LINK: src.name,
              "remarks": _("Sent by {0} ({1}): {2} by {3}").format(sender, src.name, flt(src.paid_amount),
                                                                   _("bank") if by_bank else _("cash"))}
    cc = _cost_centre(target)
    if cc:
        values["cost_center"] = cc
    draft = _make(values, None, submit=False)
    frappe.db.set_value("Payment Entry", src.name, LINK, draft.name, update_modified=False)
    return draft.name


@frappe.whitelist()
def pending():
    """This store's draft receipts waiting for money other stores sent."""
    company = _caller_company()
    rows = frappe.get_all("Payment Entry", filters={STATUS: IN_TRANSIT, "docstatus": 0, "company": company,
                                                    "payment_type": "Receive", LINK: ["is", "set"]},
                          fields=["name", "party", "posting_date", "paid_amount", "paid_to", "reference_no", LINK],
                          order_by="posting_date, creation")
    for r in rows:
        src_company, src_from = frappe.db.get_value("Payment Entry", r.get(LINK), ["company", "paid_from"]) or (None, None)
        r.store = store_name(src_company) or r.party
        r.via = frappe.db.get_value("Account", src_from, "account_type") if src_from else None
    return rows


@frappe.whitelist(methods=["POST"])
def send(amount, paid_from, to_company=None, posting_date=None, reference_no=None):
    """This store sends money to another store (to_company; the head store when not given). Returns the entries made."""
    company = _caller_company()
    to_company = to_company or head_company()
    if not to_company or to_company == company or not store_name(to_company):
        frappe.throw(_("Choose the store to send the money to."))
    amount = flt(amount)
    if amount <= 0:
        frappe.throw(_("Enter an amount."))
    kind = _check_account(paid_from, company)
    from sarkarneel531_erp.vibe_parts.no_negative_cash import check
    check(paid_from, amount, company)  # money cannot go negative
    reference_no = (reference_no or "").strip()
    if kind == "Bank" and not reference_no:
        frappe.throw(_("Enter the Reference No for a bank payment."), title=_("Reference missing"))
    date = getdate(posting_date or nowdate())
    user = frappe.session.user

    def go():
        account, party_type, party = _party(company, to_company)
        values = {"company": company, "payment_type": "Pay", "party_type": party_type, "party": party,
                  "party_account": account, "paid_from": paid_from, "paid_to": account, "posting_date": date,
                  "paid_amount": amount, "received_amount": amount, "source_exchange_rate": 1, "target_exchange_rate": 1,
                  "reference_no": reference_no or None, "reference_date": date if reference_no else None, STATUS: IN_TRANSIT,
                  "remarks": _("Sent to {0}").format(store_name(to_company))}
        cc = _cost_centre(company)
        if cc:
            values["cost_center"] = cc
        pe = _make(values, user)
        return pe, _make_draft(pe.name, to_company)

    pe, draft = _as_admin(go)
    return {"name": pe.name, "amount": amount, "draft": draft, "to": store_name(to_company)}


def _receive_one(payment_entry, company, paid_to, amount, user):
    """Lock one In Transit draft of `company`, set the account / amount and submit it (run as Administrator)."""
    pe = frappe.get_doc("Payment Entry", payment_entry, for_update=True)
    if pe.docstatus != 0 or pe.company != company or pe.get(STATUS) != IN_TRANSIT or not pe.get(LINK):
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


@frappe.whitelist(methods=["POST"])
def receive(payment_entry, paid_to, amount=None):
    """This store submits a draft receipt, with the account that got the money and the amount (may be changed)."""
    company = _caller_company()
    _check_account(paid_to, company)
    user = frappe.session.user
    pe = _as_admin(lambda: _receive_one(payment_entry, company, paid_to, amount, user))
    return {"name": pe.name, "amount": pe.paid_amount}


@frappe.whitelist(methods=["POST"])
def receive_many(payment_entries, paid_to):
    """This store receives several waiting store payments at once, all into one cash / bank account, each at the amount
    sent. Each stays its own Payment Entry. All in one go: if one cannot be received, none is kept."""
    company = _caller_company()
    _check_account(paid_to, company)
    names = frappe.parse_json(payment_entries) if isinstance(payment_entries, str) else payment_entries
    names = list(dict.fromkeys(n for n in (names or []) if n))
    if not names:
        frappe.throw(_("Tick the payments you are receiving."))
    user = frappe.session.user

    def go():
        frappe.db.savepoint("stx_receive_many")
        try:
            return [_receive_one(n, company, paid_to, None, user) for n in names]
        except Exception:
            frappe.db.rollback(save_point="stx_receive_many")
            raise

    done = _as_admin(go)
    return {"received": [{"name": pe.name, "amount": pe.paid_amount} for pe in done],
            "total": sum(flt(pe.paid_amount) for pe in done)}


def on_submit(doc, method=None):
    """A store's draft receipt is submitted (from Store Transaction or its own form): mark both Submitted."""
    link = doc.get(LINK)
    if doc.get("payment_type") == "Receive" and doc.get(STATUS) == IN_TRANSIT and link:
        doc.db_set(STATUS, DONE, update_modified=False)
        frappe.db.set_value("Payment Entry", link, {STATUS: DONE, LINK: doc.name}, update_modified=False)


def before_cancel(doc, method=None):
    """The sender's entry cannot be cancelled once the other store has received it."""
    if doc.get(STATUS) == DONE and doc.get("payment_type") == "Pay" and doc.get(LINK):
        other = frappe.db.get_value("Payment Entry", doc.get(LINK), "company")
        frappe.throw(_("{0} has already received it, ask them to cancel first").format(store_name(other) or other))


def on_cancel(doc, method=None):
    """Sender's entry cancelled before it was received: remove the draft. The receipt cancelled: the sender's payment is
    In Transit again, with a new draft."""
    link = doc.get(LINK)
    if not link or not frappe.db.exists("Payment Entry", link):
        return
    if doc.get("payment_type") == "Pay":
        if frappe.db.get_value("Payment Entry", link, "docstatus") == 0:
            frappe.delete_doc("Payment Entry", link, force=1, ignore_permissions=True)
    elif doc.get("payment_type") == "Receive" and doc.get(STATUS) == DONE:
        frappe.db.set_value("Payment Entry", link, {STATUS: IN_TRANSIT, LINK: ""}, update_modified=False)
        company = doc.company
        _as_admin(lambda: _make_draft(link, company))
