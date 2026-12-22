"""Inter-store entries: a Branch company's (RG Panel) credit sale is moved to the head company (RG Spare) by two entries.

Every store is its own company with its own books (company_stores.py), and each store is a party in the other's books:
    in RG Panel's books RG Spare is a Customer named "RG Spare", on RG Panel's Debtors account (RG Spare owes RG Panel);
    in RG Spare's books RG Panel is a Supplier named "RG Panel", on RG Spare's Creditors account (RG Spare owes RG Panel).
They are made by themselves when missing (store_party), so each store's party ledger, Accounts Receivable and Accounts
Payable show what is going on between the two stores.

A RG Panel credit invoice is booked in RG Panel's books first (Customer debit, Sales credit). When the store presses
Submit in its General Ledger (send_to_head), two journal entries are made, one in each company:

    entry in RG Panel (Branch)   Debit  Customer "RG Spare"            Credit  the customer, naming the invoice
    entry in RG Spare (Head)     Debit  the customer, no invoice named  Credit  Supplier "RG Panel"

RG Panel then shows no dues from the customer, only from RG Spare, and the invoice shows Paid (the entry settles it).
RG Spare shows the customer owing it, on its own journal entry, and the same amount owed to RG Panel until RG Spare
settles it (Inter-Store Settlement). ERPNext cannot name another company's invoice, so RG Spare's entry carries the invoice
number in "Source invoice" instead. A credit note posts the reverse: RG Spare's reversal is set against RG Spare's own
transfer entry. One pair per source invoice: a retry or a second submit makes no second one; cancelling the invoice
cancels both entries. "Transfer entry" says which side an entry is. Only an Accounts Manager or System Manager can cancel
such an entry by hand. ERPNext makes all the postings; nothing is written to the ledgers directly.

Before the stores were parties, the same amounts were kept on plain accounts ("RG Spare Current Account" in RG Panel,
"RG Panel Current Account" in RG Spare). move_old_balances (run on every migrate) moves what is left on them onto the
parties with one entry per company, then switches the old accounts off. Past entries stay as they were."""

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


MOVE = "Balance moved to party"  # Transfer entry value of the one-time entry that empties an old Current Account


def store_party(company, other_company):
    """How `other_company`'s store stands in `company`'s books: (account, party_type, party).
    In a Branch company the head is a Customer on its Debtors account; in the head a Branch is a Supplier on its
    Creditors account. The party is made when missing."""
    head = head_company()
    if company == head:
        account, party_type = frappe.get_cached_value("Company", company, "default_payable_account"), "Supplier"
    else:
        account, party_type = frappe.get_cached_value("Company", company, "default_receivable_account"), "Customer"
    party = store_name(other_company)
    if not account or not party:
        frappe.throw(
            _("{0} has no default {1} account or {2} has no Store name, so the inter-store entry cannot be made.").format(
                company, _("payable") if party_type == "Supplier" else _("receivable"), other_company),
            title=_("Inter-store party missing"),
        )
    return account, party_type, ensure_party(party_type, party, store_name(company))


def ensure_party(party_type, party, owner_store):
    """The Customer / Supplier named like the store, made (as Administrator) when missing and marked for `owner_store`,
    the store whose books it is used in, so that store's logins see and use it."""
    name_field = "customer_name" if party_type == "Customer" else "supplier_name"
    name = frappe.db.get_value(party_type, {name_field: party}, "name") or (party if frappe.db.exists(party_type, party) else None)
    if name:
        if frappe.db.get_value(party_type, name, "disabled"):
            frappe.db.set_value(party_type, name, "disabled", 0, update_modified=False)
        return name
    if party_type == "Customer":
        doc = {"doctype": "Customer", "customer_name": party, "customer_type": "Company",
               "customer_group": frappe.db.get_single_value("Selling Settings", "customer_group")
               or frappe.db.get_value("Customer Group", {"is_group": 0}, "name"),
               "territory": frappe.db.get_single_value("Selling Settings", "territory") or "All Territories"}
        mark = "custom_customer_store"
    else:
        doc = {"doctype": "Supplier", "supplier_name": party, "supplier_type": "Company",
               "supplier_group": frappe.db.get_single_value("Buying Settings", "supplier_group")
               or frappe.db.get_value("Supplier Group", {"is_group": 0}, "name")}
        mark = "custom_supplier_store"
    if frappe.get_meta(party_type).has_field(mark):
        doc[mark] = owner_store  # set before insert, so store_sharing.mark_store keeps it
    user = frappe.session.user
    frappe.set_user("Administrator")  # store_transfer.only_head_supplier lets only Administrator add this supplier
    try:
        party_doc = frappe.get_doc(doc)
        party_doc.flags.ignore_permissions = True
        party_doc.insert()
    finally:
        frappe.set_user(user)
    return party_doc.name


def party_balance(company, other_company):
    """Debit less credit of `other_company`'s store party in `company`'s books."""
    account, party_type, party = store_party(company, other_company)
    gl = frappe.qb.DocType("GL Entry")
    debit, credit = (
        frappe.qb.from_(gl)
        .select(Sum(gl.debit), Sum(gl.credit))
        .where((gl.company == company) & (gl.account == account) & (gl.party_type == party_type)
               & (gl.party == party) & (gl.is_cancelled == 0))
        .run()[0]
    )
    return flt(debit) - flt(credit)


def old_current_account(company, other_company):
    """The old plain account that stood for `other_company`'s store ("RG Panel Current Account - RGS"), or None."""
    return frappe.db.get_value(
        "Account", {"account_name": f"{store_name(other_company)} Current Account", "company": company, "is_group": 0}, "name"
    )


def _account_balance(account):
    gl = frappe.qb.DocType("GL Entry")
    debit, credit = (
        frappe.qb.from_(gl).select(Sum(gl.debit), Sum(gl.credit))
        .where((gl.account == account) & (gl.is_cancelled == 0)).run()[0]
    )
    return flt(debit) - flt(credit)


def move_old_balances():
    """Empty the old Current Accounts onto the store parties, then switch them off. For each Branch company, and in each
    of the two companies, what is left on the old account is moved by one entry (Transfer entry "Balance moved to
    party"): the old account is cleared and the store party takes the same amount. Nothing is done when the old account
    is missing or already at 0, so running it again posts nothing twice. An account is switched off only at 0. Never
    stops a migrate: a problem is written to the Error Log."""
    from sarkarneel531_erp.vibe_parts.company_stores import branch_companies

    head = head_company()
    if not head:
        return
    for branch in branch_companies():
        for company, other in ((branch, head), (head, branch)):
            account = old_current_account(company, other)
            if not account:
                continue
            frappe.db.savepoint("vp_move_old_balance")
            try:
                _move_one(company, other, account)
            except Exception:
                frappe.db.rollback(save_point="vp_move_old_balance")
                frappe.log_error(title=f"Inter-store balance not moved: {account}")


def _move_one(company, other, account):
    balance = round(_account_balance(account), 2)
    if balance:
        party_account, party_type, party = store_party(company, other)
        amt = abs(balance)
        # balance > 0 (a debit is left): credit the old account, debit the party; the other way round when a credit is left
        old_row = (account, store_of(company), 0, amt) if balance > 0 else (account, store_of(company), amt, 0)
        party_row = (party_account, store_of(company), amt, 0, {"party_type": party_type, "party": party}) if balance > 0 \
            else (party_account, store_of(company), 0, amt, {"party_type": party_type, "party": party})
        was_off = frappe.db.get_value("Account", account, "disabled")
        if was_off:
            frappe.db.set_value("Account", account, "disabled", 0, update_modified=False)
        post(company, frappe.utils.today(),
             _("{0} was kept on {1}; it is moved to the party {2} ({3}), where {4} is now kept.").format(
                 frappe.format_value(amt, {"fieldtype": "Currency"}), account, party, _(party_type), store_name(other)),
             [old_row, party_row], {LEG: MOVE})
        balance = round(_account_balance(account), 2)
    if not balance and not frappe.db.get_value("Account", account, "disabled"):
        frappe.db.set_value("Account", account, "disabled", 1, update_modified=False)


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
        row.setdefault("user_remark", remark)  # shown in the General Ledger's Remarks, in both stores' books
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
        if any((r.account or "").endswith(" Current Account - " + frappe.get_cached_value("Company", entry.company, "abbr"))
               for r in entry.accounts):
            # an entry made before the stores were parties: its reversal is back on the old account, move it on too
            move_old_balances()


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
    original = {}  # side -> the sale's own transfer entry, for a credit note
    if doc.get("is_return"):
        for leg in (STORE_SIDE, LEDGER_SIDE):
            original[leg] = frappe.db.get_value(
                "Journal Entry", {SOURCE: doc.return_against, LEG: leg, "docstatus": 1}, "name"
            )
        if not original[LEDGER_SIDE]:
            return  # the sale it returns was never moved to RG Spare
    original_head_entry = original.get(LEDGER_SIDE)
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
    # the other store as a party: Customer "RG Spare" in the branch's books, Supplier "RG Panel" in the head's
    branch_acc, branch_pt, branch_p = store_party(doc.company, head)
    head_acc, head_pt, head_p = store_party(head, doc.company)
    store_in_branch = {"party_type": branch_pt, "party": branch_p}
    store_in_head = {"party_type": head_pt, "party": head_p}
    # a credit note's reversal is set against the sale's own transfer entry on that side, when that entry already
    # used the party (an entry made before the stores were parties used the old Current Account instead)
    for leg, row in ((STORE_SIDE, store_in_branch), (LEDGER_SIDE, store_in_head)):
        if original.get(leg) and frappe.db.exists("Journal Entry Account", {
            "parent": original[leg], "party_type": row["party_type"], "party": row["party"]}):
            row.update(reference_type="Journal Entry", reference_name=original[leg])
    debtors = doc.debit_to
    head_debtors = frappe.get_cached_value("Company", head, "default_receivable_account")
    short_store, short_a = store_name(doc.company), store_name(head)
    entries = {
        STORE_SIDE: (
            doc.company,
            _("Transfer entry in {0} for {1} (customer {2}): {3} now owes the amount, {0} is due from {3}.").format(
                short_store, doc.name, doc.customer, short_a
            ),
            [debit(branch_acc, store, store_in_branch), credit(debtors, store, branch_party)],
        ),
        LEDGER_SIDE: (
            head,
            _("Matching entry in {3} for {1} (customer {2}): the customer owes {3}, which owes {0}.").format(
                short_store, doc.name, doc.customer, short_a
            ),
            [debit(head_debtors, head_store, head_party), credit(head_acc, head_store, store_in_head)],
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
    if not (doc.get(SOURCE) or doc.get(SETTLEMENT) or doc.get(LEG) == MOVE) or _CANCELLING["on"]:
        return
    if frappe.session.user == "Administrator" or ALLOWED & set(frappe.get_roles()):
        return
    frappe.throw(
        _("This entry belongs to an inter-store transfer. Only an Accounts Manager can cancel it by hand; cancel the invoice instead."),
        title=_("Not allowed"),
    )


def due_from_store(branch_company):
    """What the Branch company is owed by RG Spare: Customer "RG Spare" in the branch's books, debit less credit (plus
    anything still left on the old "RG Spare Current Account", which move_old_balances clears)."""
    head = head_company()
    old = old_current_account(branch_company, head)
    return party_balance(branch_company, head) + (_account_balance(old) if old else 0)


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
                     description="Which side of the transfer this entry is: in the selling store, or in RG Spare (or the one-time entry that moved an old Current Account onto the store party)."),
                dict(marks, fieldname=SETTLEMENT, label="Inter-store settlement", insert_after=LEG,
                     description="The Inter-Store Settlement this entry was made for."),
            ]
        },
        update=True,
    )
    frappe.clear_cache(doctype="Journal Entry")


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
