"""Setup records the business needs on every site (branches, cost centres, warehouses, item
groups, roles...). Each entry is created if missing and left alone if it exists, so live
data is never overwritten."""

import re

import frappe

RECEIPT_HTML = """<style>
.rcpt { width: 80mm; max-width: 80mm; font-family: monospace; font-size: 12px; color: #000; }
.rcpt table { width: 100%; border-collapse: collapse; }
.rcpt th, .rcpt td { padding: 1px 2px; vertical-align: top; }
.rcpt .r { text-align: right; }
.rcpt .c { text-align: center; }
.rcpt hr { border: 0; border-top: 1px dashed #000; margin: 4px 0; }
@page { size: 80mm auto; margin: 2mm; }
</style>
<div class="rcpt">
  <div class="c"><b>{{ doc.company }}</b></div>
  <div class="c">{{ doc.pos_profile or "" }}</div>
  <hr>
  <div>Bill: {{ doc.name }}</div>
  <div>Date: {{ doc.get_formatted("posting_date") }} {{ (doc.posting_time or "")|string }}</div>
  <div>Customer: {{ doc.customer_name or doc.customer }}</div>
  <hr>
  <table>
    <tr><th>Item</th><th class="r">Qty</th><th class="r">Rate</th><th class="r">Amount</th></tr>
    {% for row in doc.items %}
    <tr>
      <td>{{ row.custom_billed_as or row.item_name }}</td>
      <td class="r">{{ row.get_formatted("qty", doc) }}</td>
      <td class="r">{{ row.get_formatted("rate", doc) }}</td>
      <td class="r">{{ row.get_formatted("amount", doc) }}</td>
    </tr>
    {% endfor %}
  </table>
  <hr>
  <table>
    <tr><td>Total Qty</td><td class="r">{{ doc.total_qty }}</td></tr>
    {% if doc.discount_amount %}<tr><td>Discount</td><td class="r">{{ doc.get_formatted("discount_amount") }}</td></tr>{% endif %}
    <tr><td><b>Grand Total</b></td><td class="r"><b>{{ doc.get_formatted("grand_total") }}</b></td></tr>
    {% for p in doc.payments %}{% if p.amount %}
    <tr><td>{{ p.mode_of_payment }}</td><td class="r">{{ p.get_formatted("amount", doc) }}</td></tr>
    {% endif %}{% endfor %}
    {% if doc.change_amount %}<tr><td>Change</td><td class="r">{{ doc.get_formatted("change_amount") }}</td></tr>{% endif %}
  </table>
  <hr>
  <div class="c">Thank you! Visit again</div>
</div>
"""

# [{"doctype": "Branch", "branch": "Mumbai"}, ...] - include the field that names the record.
RECORDS: list[dict] = [
    {"doctype": "Role", "role_name": "Business Owner", "desk_access": 1},
    {"doctype": "Role", "role_name": "Sales and Purchase Executive", "desk_access": 1},
    {"doctype": "Role", "role_name": "Cashier", "desk_access": 1},
    {
        "doctype": "Print Format",
        "name": "POS Receipt 80mm",
        "doc_type": "POS Invoice",
        "module": "Sarkarneel531 Erp",
        "custom_format": 1,
        "print_format_type": "Jinja",
        "standard": "No",
        "html": RECEIPT_HTML,
        "disabled": 0,
    },
]

# Role profiles: name -> roles (roles that do not exist on the site are skipped)
ROLE_PROFILES = {
    "Owner / General Manager": [
        "System Manager", "Accounts Manager", "Accounts User", "Sales Manager", "Purchase Manager",
        "Stock Manager", "Item Manager", "Report Manager", "Business Owner",
    ],
    "Sales and Purchase Executive": [
        "Sales and Purchase Executive", "Purchase User", "Stock User", "Sales User",
    ],
    "Cashier": ["Cashier"],
}

# roles that may see cost fields (permlevel 1)
COST_VIEW_ROLES = ["Business Owner", "System Manager", "Stock Manager", "Accounts Manager", "Accounts User", "Purchase Manager"]
COST_FIELDS = {
    "Item": ["valuation_rate", "last_purchase_rate"],
    "Sales Invoice Item": ["valuation_rate", "incoming_rate", "margin_type", "margin_rate_or_amount", "rate_with_margin", "base_rate_with_margin"],
    "POS Invoice Item": ["valuation_rate", "incoming_rate", "margin_type", "margin_rate_or_amount", "rate_with_margin", "base_rate_with_margin"],
}

TAX_DOCTYPES = [
    "Sales Invoice", "POS Invoice", "Purchase Order", "Purchase Receipt", "Purchase Invoice",
    "Quotation", "Sales Order", "Delivery Note",
]
HIDEABLE_TYPES = {"Section Break", "Data", "Link", "Select", "Table", "Currency", "Float", "Check", "Small Text", "Dynamic Link", "Column Break"}
TAX_RE = re.compile(
    r"(^|_)(tax|taxes|itc|tds|tcs|cess|igst|cgst|sgst|gst\w*|hsn\w*)(_|$)|other_charges|place_of_supply|reverse_charge"
)
TAX_NAMES = ["shipping_rule", "other_charges_calculation", "taxes_and_charges", "tax_category"]

JE_HIDE = [
    "finance_book", "multi_currency", "apply_tds", "tax_withholding_category", "tax_withholding_group",
    "ignore_tax_withholding_threshold", "override_tax_withholding_entries", "tax_withholding_entries",
    "cheque_no", "cheque_date", "clearance_date", "pay_to_recd_from", "letter_head", "select_print_heading",
    "from_template", "bill_no", "bill_date", "due_date", "is_opening", "write_off_based_on",
    "get_outstanding_invoices", "write_off_amount", "mode_of_payment", "total_amount_currency",
    "total_amount", "total_amount_in_words", "for_all_stock_asset_accounts", "stock_asset_account",
    "periodic_entry_difference_account", "get_balance_for_periodic_accounting", "auto_repeat",
    "reversal_of", "stock_entry", "payment_order", "process_deferred_accounting",
    "inter_company_journal_entry_reference", "is_system_generated", "title", "custom_remark", "remark",
    "party_not_required", "company_gstin", "ineligibility_reason",
    "reference", "printing_settings", "more_info", "addtional_info", "more_info_section", "section_break_reference",
]
JE_ACCOUNT_HIDE = [
    "account_type", "bank_account", "project", "account_currency", "exchange_rate", "debit", "credit",
    "reference_type", "reference_name", "reference_due_date", "reference_detail_no", "advance_voucher_type",
    "advance_voucher_no", "is_tax_withholding_account", "is_advance", "user_remark", "against_account",
    "gst_tax_type",
]
JE_ACCOUNT_LIST = ["account", "debit_in_account_currency", "credit_in_account_currency", "cost_center", "party_type", "party"]
SI_ITEM_LIST = ["item_code", "custom_billed_as", "qty", "rate", "uom", "amount"]


def _hide(setters, doctype, meta, only_names=None):
    for df in meta.fields:
        if only_names is not None:
            hit = df.fieldname in only_names
        else:
            hit = bool(TAX_RE.search(df.fieldname)) or df.fieldname in TAX_NAMES
        if not hit or df.reqd or df.mandatory_depends_on:
            continue
        if only_names is None and df.fieldtype not in HIDEABLE_TYPES:
            continue
        setters.append((doctype, df.fieldname, "hidden", "1", "Check"))


def property_setters():
    """Property setters built from the live forms; missing fields are skipped."""
    s: list[tuple] = []
    # 1. no tax
    for dt in TAX_DOCTYPES:
        _hide(s, dt, frappe.get_meta(dt))
        child = f"{dt} Item"
        if frappe.db.exists("DocType", child):
            _hide(s, child, frappe.get_meta(child))
    for dt in ["Item", "Customer", "Supplier"]:
        _hide(s, dt, frappe.get_meta(dt))
    # 4. simplified journal entry
    je = frappe.get_meta("Journal Entry")
    _hide(s, "Journal Entry", je, only_names=set(JE_HIDE))
    jea = frappe.get_meta("Journal Entry Account")
    _hide(s, "Journal Entry Account", jea, only_names=set(JE_ACCOUNT_HIDE))
    for df in jea.fields:
        want = df.fieldname in JE_ACCOUNT_LIST
        if bool(df.in_list_view) != want:
            s.append(("Journal Entry Account", df.fieldname, "in_list_view", "1" if want else "0", "Check"))
    # 5. cost fields only for permlevel 1 roles
    for dt, names in COST_FIELDS.items():
        for n in names:
            s.append((dt, n, "permlevel", "1", "Int"))
    # 6. editable remarks after submit
    for dt in ("Sales Invoice", "POS Invoice"):
        for df in frappe.get_meta(dt).fields:
            if "remark" in df.fieldname and df.fieldtype in ("Small Text", "Text", "Data", "Long Text") and not df.read_only:
                s.append((dt, df.fieldname, "allow_on_submit", "1", "Check"))
    # 7. sales grid columns, totals visible
    sii = frappe.get_meta("Sales Invoice Item")
    for df in sii.fields:
        want = df.fieldname in SI_ITEM_LIST
        if bool(df.in_list_view) != want:
            s.append(("Sales Invoice Item", df.fieldname, "in_list_view", "1" if want else "0", "Check"))
    for n in ("total_qty", "total", "grand_total"):
        s.append(("Sales Invoice", n, "hidden", "0", "Check"))
    return s


def _role_profiles():
    for name, roles in ROLE_PROFILES.items():
        roles = [r for r in roles if frappe.db.exists("Role", r)]
        if frappe.db.exists("Role Profile", name):
            continue
        frappe.get_doc({"doctype": "Role Profile", "role_profile": name, "roles": [{"role": r} for r in roles]}).insert(
            ignore_permissions=True
        )


def _perm(doctype, role, permlevel=0, **flags):
    """Create-or-update one Custom DocPerm row (copies the standard rows first)."""
    from frappe.permissions import add_permission, update_permission_property

    if not frappe.db.exists("Role", role):
        return
    if permlevel > 0:
        # never create an orphan permlevel row: the role must already have level 0 access
        has0 = frappe.db.exists("Custom DocPerm", {"parent": doctype, "role": role, "permlevel": 0}) or (
            frappe.db.exists("DocPerm", {"parent": doctype, "role": role, "permlevel": 0})
        )
        if not has0:
            return
    add_permission(doctype, role, permlevel)
    for k, v in flags.items():
        update_permission_property(doctype, role, permlevel, k, v)


def _permissions():
    # cost fields: permlevel 1 read for the people who may see costs
    for dt in ("Item", "Sales Invoice", "POS Invoice"):
        for role in COST_VIEW_ROLES:
            _perm(dt, role, 1, read=1)
    for role in ("Stock Manager", "System Manager"):
        _perm("Item", role, 1, read=1, write=1)
    # Cashier: sell and close, never cancel or amend
    for dt in ("Sales Invoice", "POS Invoice", "POS Opening Entry", "POS Closing Entry"):
        _perm(dt, "Cashier", 0, read=1, write=1, create=1, submit=1, cancel=0, amend=0, delete=0)
    _perm("Customer", "Cashier", 0, read=1, create=1, write=0)  # no editing of credit limits
    for dt in ("Item", "Item Group", "Item Price", "Warehouse", "Mode of Payment", "POS Profile", "Price List",
               "UOM", "Company", "Cost Center", "Customer Group", "Territory", "Bin", "Brand"):
        _perm(dt, "Cashier", 0, read=1)


def apply():
    for rec in RECORDS:
        rec = dict(rec)
        doctype = rec["doctype"]
        meta = frappe.get_meta(doctype)
        key = (meta.autoname or "").replace("field:", "") if (meta.autoname or "").startswith("field:") else "name"
        name = rec.get(key) or rec.get("name")
        if name and frappe.db.exists(doctype, name):
            continue
        try:
            frappe.get_doc(rec).insert(ignore_permissions=True)
        except frappe.DuplicateEntryError:
            frappe.db.rollback()  # already there under its own naming rule
    _role_profiles()
    from .install import _apply_setters

    _apply_setters(property_setters())
    _permissions()
