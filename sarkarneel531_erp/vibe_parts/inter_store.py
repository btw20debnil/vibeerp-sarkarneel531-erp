"""Inter-store entries: a Branch company's (RG Panel) credit sale is moved to the head company (RG Spare) by two entries.

Every store is its own company with its own books (company_stores.py). A RG Panel credit invoice is booked in RG Panel's
books first (Customer debit, Sales credit). When it is submitted, two journal entries are made by themselves, one in each
company:

    entry in RG Panel (Branch)   Debit  "RG Spare Current Account"   Credit  Customer, naming the invoice
    entry in RG Spare (Head)     Debit  Customer, no invoice named   Credit  "RG Panel Current Account"

RG Panel then shows no customer dues, only the amount due from RG Spare, and the invoice shows Paid (the entry settles
it). RG Spare shows the customer owing it, on its own journal entry, and the same amount payable to RG Panel until RG Spare
settles it (Inter-Store Settlement). ERPNext cannot name another company's invoice, so RG Spare's entry carries the invoice
number in "Source invoice" instead. A credit note posts the reverse: RG Spare's reversal is set against RG Spare's own
transfer entry. One pair per source invoice: a retry or a second submit makes no second one; cancelling the invoice
cancels both entries. "Transfer entry" says which side an entry is. Only an Accounts Manager or System Manager can cancel
such an entry by hand. ERPNext makes all the postings; nothing is written to the ledgers directly. The Current Accounts
are ordinary accounts of each company, made as data."""

import frappe
from frappe import _
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.query_builder.functions import Sum
from frappe.utils import flt

from sarkarneel531_erp.vibe_parts.company_stores import head_company, store_name, store_of
from sarkarneel531_erp.vibe_parts.customer_ledger_store import transfer_store

SOURCE = "custom_source_invoice"
SETTLEMENT = "custom_inter_store_settlement"
LEG = "custom_transfer_leg"
STORE_SIDE, LEDGER_SIDE = "Selling store", "RG Spare"  # saved values of the Transfer entry field
ALLOWED = {"Accounts Manager", "System Manager"}
# set while the invoice or settlement itself cancels its own entries
_CANCELLING = {"on": False}


def current_account(company, other_company):
    """The account in `company` that stands for `other_company`'s store ("RG Panel Current Account - RGS" in the head)."""
    account_name = f"{store_name(other_company)} Current Account"
    name = frappe.db.get_value("Account", {"account_name": account_name, "company": company, "is_group": 0}, "name")
    if not name:
        ensure_current_accounts()
        name = frappe.db.get_value("Account", {"account_name": account_name, "company": company, "is_group": 0}, "name")
    if not name:
        frappe.throw(
            _("The account {0} is missing for {1}, so the inter-store entry cannot be made.").format(account_name, company),
            title=_("Inter-store account missing"),
        )
    return name


def ensure_current_accounts():
    """Make the Current Accounts that are missing: in each Branch company "<head> Current Account" under Current Assets
    (due from the head), in the head "<branch> Current Account" under Current Liabilities (payable to the branch)."""
    from sarkarneel531_erp.vibe_parts.company_stores import branch_companies

    head = head_company()
    if not head:
        return
    for branch in branch_companies():
        for company, other, group, root in ((branch, head, "Current Assets", "Asset"),
                                            (head, branch, "Current Liabilities", "Liability")):
            account_name = f"{store_name(other)} Current Account"
            if frappe.db.exists("Account", {"account_name": account_name, "company": company}):
                continue
            parent = frappe.db.get_value("Account", {"company": company, "account_name": group, "is_group": 1}, "name") \
                or frappe.db.get_value("Account", {"company": company, "root_type": root, "is_group": 1}, "name",
                                       order_by="lft desc")
            if not parent:
                continue
            acc = frappe.get_doc({"doctype": "Account", "account_name": account_name, "company": company,
                                  "parent_account": parent, "is_group": 0})
            acc.flags.ignore_permissions = True
            acc.insert()


def post(company, posting_date, remark, rows, marks):
    """One balanced journal entry in `company`. rows: (account, store, debit, credit[, extra row values]); the store is
    both the cost centre and the Store."""
    entry = frappe.new_doc("Journal Entry")
    entry.update({"voucher_type": "Journal Entry", "company": company, "posting_date": posting_date, "user_remark": remark})
    entry.update(marks)
    has_store = frappe.get_meta("Journal Entry Account").has_field("store")
    for acc, store, debit, credit, *extra in rows:
        row = {"account": acc, "cost_center": store, "debit_in_account_currency": debit, "credit_in_account_currency": credit}
        if has_store:
            row["store"] = store
        if extra:
            row.update(extra[0])
        entry.append("accounts", row)
    entry.flags.ignore_permissions = True  # a system entry made by the invoice or the settlement itself
    # ERPNext also checks the user may read each party account (erpnext/accounts/party.py check_account_permission); a
    # store user is limited to their own company, so the entry in the other company is made as Administrator and then
    # shows the store user as its owner.
    user = frappe.session.user
    frappe.set_user("Administrator")
    try:
        entry.insert()
        entry.submit()
    finally:
        frappe.set_user(user)
    if user != "Administrator":
        frappe.db.set_value("Journal Entry", entry.name, "owner", user, update_modified=False)
    return entry.name


def cancel_linked(field, value):
    """Cancel the submitted journal entries made for this source document (in any company)."""
    for name in frappe.get_all("Journal Entry", filters={field: value, "docstatus": 1}, pluck="name"):
        entry = frappe.get_doc("Journal Entry", name)
        entry.flags.ignore_permissions = True
        _CANCELLING["on"] = True
        try:
            entry.cancel()
        finally:
            _CANCELLING["on"] = False


def _receivable(doc):
    """What the invoice put on the customer's account: debits less credits on its receivable account."""
    gl = frappe.qb.DocType("GL Entry")
    debit, credit = (
        frappe.qb.from_(gl)
        .select(Sum(gl.debit), Sum(gl.credit))
        .where(
            (gl.voucher_type == "Sales Invoice")
            & (gl.voucher_no == doc.name)
            & (gl.account == doc.debit_to)
            & (gl.is_cancelled == 0)
        )
        .run()[0]
    )
    return flt(debit) - flt(credit)


def send_entries(doc):
    """Make the two linked transfer entries for this invoice (the store's, and RG Spare's). Called by the Submit button in the
    store's General Ledger (send_to_head); it is not run when the invoice is submitted."""
    store = transfer_store(doc)
    head = head_company()
    if not store or not head:
        return
    original_head_entry = None
    if doc.get("is_return"):
        original_head_entry = frappe.db.get_value(
            "Journal Entry", {SOURCE: doc.return_against, LEG: LEDGER_SIDE, "docstatus": 1}, "name"
        )
        if not original_head_entry:
            return  # the sale it returns was never moved to RG Spare
    amount = _receivable(doc)
    if not flt(amount):
        return
    amt, forward = abs(amount), amount > 0

    def debit(account, where, extra=None):
        return (account, where, amt, 0, extra or {}) if forward else (account, where, 0, amt, extra or {})

    def credit(account, where, extra=None):
        return (account, where, 0, amt, extra or {}) if forward else (account, where, amt, 0, extra or {})

    party = {"party_type": "Customer", "party": doc.customer}
    # RG Panel's entry names the invoice it settles (the original invoice for a credit note): ERPNext keeps the open
    # amount of that invoice right. RG Spare's entry cannot name another company's invoice; its reversal is set against
    # RG Spare's own transfer entry instead.
    # a credit note that keeps its own open amount (update_outstanding_for_self, ERPNext v16's default) is closed itself;
    # an older-style one reduces the original invoice
    named = doc.return_against if doc.get("is_return") and not doc.get("update_outstanding_for_self") else doc.name
    branch_party = dict(party, reference_type="Sales Invoice", reference_name=named)
    head_party = dict(party)
    if original_head_entry:
        head_party.update(reference_type="Journal Entry", reference_name=original_head_entry)
    head_store = store_of(head)
    store_a, store_x = current_account(doc.company, head), current_account(head, doc.company)
    debtors = doc.debit_to
    head_debtors = frappe.get_cached_value("Company", head, "default_receivable_account")
    short_store, short_a = store_name(doc.company), store_name(head)
    entries = {
        STORE_SIDE: (
            doc.company,
            _("Transfer entry in {0} for {1} (customer {2}): {3} now owes the amount, {0} is due from {3}.").format(
                short_store, doc.name, doc.customer, short_a
            ),
            [debit(store_a, store), credit(debtors, store, branch_party)],
        ),
        LEDGER_SIDE: (
            head,
            _("Matching entry in {3} for {1} (customer {2}): the customer owes {3}, which owes {0}.").format(
                short_store, doc.name, doc.customer, short_a
            ),
            [debit(head_debtors, head_store, head_party), credit(store_x, head_store)],
        ),
    }
    for leg, (company, remark, rows) in entries.items():
        if frappe.db.exists("Journal Entry", {SOURCE: doc.name, LEG: leg, "docstatus": 1}):
            continue  # one entry per side per source invoice
        post(company, doc.posting_date, remark, rows, {SOURCE: doc.name, LEG: leg})


def on_invoice_cancel(doc, method=None):
    if frappe.db.exists("Journal Entry", {SOURCE: doc.name, "docstatus": 1}):
        cancel_linked(SOURCE, doc.name)


def guard_cancel(doc, method=None):
    """Only authorised users cancel or change an inter-store or settlement entry by hand."""
    if not (doc.get(SOURCE) or doc.get(SETTLEMENT)) or _CANCELLING["on"]:
        return
    if frappe.session.user == "Administrator" or ALLOWED & set(frappe.get_roles()):
        return
    frappe.throw(
        _("This entry belongs to an inter-store transfer. Only an Accounts Manager can cancel it by hand; cancel the invoice instead."),
        title=_("Not allowed"),
    )


def due_from_store(branch_company):
    """What the Branch company is owed by RG Spare: its RG Spare Current Account, debit less credit."""
    head = head_company()
    gl = frappe.qb.DocType("GL Entry")
    debit, credit = (
        frappe.qb.from_(gl)
        .select(Sum(gl.debit), Sum(gl.credit))
        .where((gl.account == current_account(branch_company, head)) & (gl.is_cancelled == 0))
        .run()[0]
    )
    return flt(debit) - flt(credit)


def open_transfers(company, customer=None):
    """Open amounts on the head company's transfer entries: [{name, source, posting_date, creation, open}], oldest first,
    for one customer or (no customer given) for all. Read from the Payment Ledger, the same place ERPNext reads an
    invoice's open amount from."""
    return frappe.db.sql(
        """
        select je.name, je.custom_source_invoice as source, je.posting_date, je.creation, sum(ple.amount) as open
        from `tabPayment Ledger Entry` ple
        join `tabJournal Entry` je on je.name = ple.against_voucher_no
        where ple.against_voucher_type = 'Journal Entry' and ple.party_type = 'Customer'
          and (%(customer)s is null or ple.party = %(customer)s)
          and ple.company = %(company)s and ple.delinked = 0 and ifnull(je.custom_source_invoice, '') != ''
        group by je.name, je.custom_source_invoice, je.posting_date, je.creation
        having sum(ple.amount) > 0.005
        order by je.posting_date, je.creation
        """,
        {"company": company, "customer": customer},
        as_dict=True,
    )


def setup():
    from sarkarneel531_erp.vibe_parts import company_stores

    company_stores.setup()  # the Store name / Store role fields on Company
    marks = {"no_copy": 1, "read_only": 1, "print_hide": 1, "fieldtype": "Data"}
    create_custom_fields(
        {
            "Journal Entry": [
                dict(marks, fieldname=SOURCE, label="Source invoice", insert_after="user_remark",
                     description="The RG Panel invoice this inter-store entry was made for."),
                dict(marks, fieldname=LEG, label="Transfer entry", insert_after=SOURCE,
                     description="Which side of the transfer this entry is: in the selling store, or in RG Spare."),
                dict(marks, fieldname=SETTLEMENT, label="Inter-store settlement", insert_after=LEG,
                     description="The Inter-Store Settlement this entry was made for."),
            ]
        },
        update=True,
    )
    frappe.clear_cache(doctype="Journal Entry")
    ensure_current_accounts()


def sent_to_head(invoice):
    return bool(frappe.db.exists("Journal Entry", {SOURCE: invoice, LEG: STORE_SIDE, "docstatus": 1}))


@frappe.whitelist(methods=["POST"])
def send_to_head(invoice: str):
    """The Submit button in the store's General Ledger: move this invoice's customer dues to RG Spare (two entries)."""
    doc = frappe.get_doc("Sales Invoice", invoice)
    doc.check_permission("write")
    if doc.docstatus != 1:
        frappe.throw(_("Submit the invoice first."))
    if not transfer_store(doc):
        frappe.throw(_("This invoice is not made to be moved to {0}.").format(store_name(head_company())))
    if sent_to_head(invoice):
        frappe.throw(_("{0} is already sent to {1}.").format(invoice, store_name(head_company())))
    send_entries(doc)
    if not sent_to_head(invoice):
        frappe.throw(_("{0} could not be sent: nothing is due on it, or it returns a sale that was never sent.").format(invoice))
    return {"sent": invoice}
