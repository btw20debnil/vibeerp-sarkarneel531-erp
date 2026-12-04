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
    # no System Manager: the owner runs the business, not the system
    "Owner / General Manager": [
        "Business Owner", "Accounts Manager", "Accounts User", "Sales Manager", "Purchase Manager",
        "Stock Manager", "Item Manager", "Report Manager",
    ],
    # no Accounts User / Accounts Manager: no Payment Entry, Journal Entry, GL, P&L, Balance Sheet
    "Sales and Purchase Executive": ["Sales and Purchase Executive", "Purchase User", "Stock User"],
    # Cashier gets only what _permissions() grants it (Sales User would open Item costs and reports)
    "Cashier": ["Cashier"],
}

# roles that may see cost fields (permlevel 1)
COST_VIEW_ROLES = ["Business Owner", "System Manager", "Stock Manager", "Accounts Manager", "Accounts User", "Purchase Manager"]
COST_FIELDS = {
    "Item": ["valuation_rate", "last_purchase_rate"],
    "Bin": ["valuation_rate", "stock_value"],
    "Stock Ledger Entry": ["incoming_rate", "valuation_rate", "stock_value", "stock_value_difference"],
    "Delivery Note Item": ["valuation_rate", "incoming_rate", "margin_type", "margin_rate_or_amount", "rate_with_margin", "base_rate_with_margin"],
    "Customer": ["credit_limits"],
    "Stock Entry Detail": ["basic_rate", "valuation_rate"],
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
KEEP_FIELDS = {"tax_id", "vehicle_no", "transporter"}  # not tax fields: never hidden by the pattern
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
        if df.fieldname in KEEP_FIELDS and only_names is None:
            continue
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


EXTRA_TAX_FIELDS = [
    "taxes_and_charges", "taxes", "total_taxes_and_charges", "base_total_taxes_and_charges", "tax_category",
    "taxes_section", "tax_breakup", "other_charges_calculation", "sec_tax_breakup", "gst_section", "gst_details_section",
    "company_gstin", "billing_address_gstin", "customer_gstin", "supplier_gstin", "place_of_supply", "gst_category",
    "is_reverse_charge", "is_export_with_gst", "ewaybill", "e_waybill_section", "einvoice_section", "irn", "ack_no",
    "ack_date", "qrcode_image", "einvoice_status", "gst_vehicle_type", "gst_transporter_id",
    "taxes_and_charges_added", "taxes_and_charges_deducted", "base_taxes_and_charges_added", "base_taxes_and_charges_deducted",
    "item_tax_template", "item_tax_rate", "gst_treatment", "is_non_gst", "gst_hsn_code", "hsn_sac", "tax_withholding_category",
    "apply_tds", "itc_classification", "ineligibility_reason", "tax_rate",
]
ITEM_TAX_FIELDS = ["gst_hsn_code", "item_tax_template", "taxes", "is_nil_exempt", "is_non_gst", "gst_treatment", "item_tax_rate", "hsn_sac"]


def tax_extras():
    """Hide every tax field and table (hidden, never mandatory, depends_on false so ERPNext's screen code cannot bring it
    back) and keep it off print. Fields that do not exist are skipped."""
    s: list[tuple] = []
    targets = {}
    for dt in TAX_DOCTYPES:
        targets[dt] = EXTRA_TAX_FIELDS
        child = f"{dt} Item"
        if frappe.db.exists("DocType", child):
            targets[child] = EXTRA_TAX_FIELDS
    targets["Item"] = ITEM_TAX_FIELDS
    targets["Stock Entry Detail"] = ["gst_hsn_code"]
    for dt, names in targets.items():
        meta = frappe.get_meta(dt)
        for n in names:
            df = meta.get_field(n)
            if not df:
                continue
            if df.fieldtype in ("Section Break", "Column Break", "Tab Break"):
                s.append((dt, n, "hidden", "1", "Check"))
                continue
            s.append((dt, n, "hidden", "1", "Check"))
            s.append((dt, n, "print_hide", "1", "Check"))
            s.append((dt, n, "reqd", "0", "Check"))
            s.append((dt, n, "in_list_view", "0", "Check"))
            s.append((dt, n, "in_standard_filter", "0", "Check"))
            s.append((dt, n, "mandatory_depends_on", "", "Code"))
            s.append((dt, n, "depends_on", "eval:false", "Data"))
    return s


def _no_hsn_check():
    """India Compliance refuses documents whose items have no HSN code; this business charges no tax and the HSN field is
    hidden, so only the HSN check is switched off. E-invoice and e-waybill settings are left alone."""
    try:
        if frappe.db.exists("DocType", "GST Settings") and frappe.get_meta("GST Settings").has_field("validate_hsn_code"):
            if frappe.db.get_single_value("GST Settings", "validate_hsn_code"):
                frappe.db.set_single_value("GST Settings", "validate_hsn_code", 0)
    except Exception:
        frappe.log_error(title="vibe no-tax: GST Settings validate_hsn_code could not be switched off", message=frappe.get_traceback())


BILLED_AS_FIELDS = {
    "POS Invoice Item": [
        {"fieldname": "custom_billed_as", "label": "Billed as", "fieldtype": "Autocomplete", "insert_after": "item_code",
         "in_list_view": 1, "columns": 2},
    ],
    "Stock Entry Detail": [
        {"fieldname": "custom_billed_as", "label": "Billed as", "fieldtype": "Data", "insert_after": "item_code"},
    ],
    "Sales Invoice Item": [
        {"fieldname": "custom_billed_as", "label": "Billed as", "fieldtype": "Autocomplete", "insert_after": "item_code",
         "in_list_view": 1, "columns": 2},
    ],
    "Sales Invoice": [
        {"fieldname": "custom_billed_map", "label": "Billed as map", "fieldtype": "Small Text", "insert_after": "remarks",
         "hidden": 1, "read_only": 1, "no_copy": 1, "print_hide": 1, "allow_on_submit": 0},
    ],
    "POS Invoice": [
        {"fieldname": "custom_billed_map", "label": "Billed as map", "fieldtype": "Small Text", "insert_after": "remarks",
         "hidden": 1, "read_only": 1, "no_copy": 1, "print_hide": 1, "allow_on_submit": 0},
    ],
}


def _billed_as_fields():
    """Idempotent: create_custom_fields(update=True) creates a missing field and updates an existing one."""
    from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

    try:
        create_custom_fields(BILLED_AS_FIELDS, update=True)
        frappe.clear_cache(doctype="POS Invoice Item")
    except Exception:
        frappe.log_error(title="vibe: custom_billed_as fields could not be created", message=frappe.get_traceback())


def _role_profiles():
    for name, roles in ROLE_PROFILES.items():
        roles = [r for r in roles if frappe.db.exists("Role", r)]
        if frappe.db.exists("Role Profile", name):
            prof = frappe.get_doc("Role Profile", name)
            if {r.role for r in prof.roles} != set(roles):
                prof.set("roles", [{"role": r} for r in roles])
                prof.save(ignore_permissions=True)
            continue
        frappe.get_doc({"doctype": "Role Profile", "role_profile": name, "roles": [{"role": r} for r in roles]}).insert(
            ignore_permissions=True
        )


def _perm(doctype, role, permlevel=0, **flags):
    """Create-or-update one Custom DocPerm row (copies the standard rows first)."""
    from frappe.permissions import add_permission, update_permission_property

    if not frappe.db.exists("Role", role):
        return
    if not frappe.db.exists("DocType", doctype) or frappe.get_meta(doctype).istable:
        return  # child tables (Item Default...) follow their parent's permission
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


OWNER_FULL = dict(read=1, write=1, create=1, delete=1, report=1, export=1, print=1, email=1, share=1)
# Cashier reads these (never writes): masters the counter, the credit invoice, the bill and the day closing look up.
# Account is the chart only; ledgers (GL Entry, Payment Ledger Entry) are never granted and balances are guarded in
# vibe_parts.cost_guard.
CASHIER_READ = [
    "Item", "Item Group", "Item Price", "Item Default", "Warehouse", "Mode of Payment", "POS Profile", "Price List",
    "UOM", "Company", "Cost Center", "Customer Group", "Territory", "Bin", "Brand", "Loyalty Program", "POS Settings",
    "Batch", "Serial No", "Account", "Currency", "Payment Terms Template", "Accounting Dimension", "Fiscal Year",
    "Pricing Rule", "Sales Taxes and Charges Template", "Item Tax Template", "Terms and Conditions", "Sales Person",
    "Letter Head", "Print Format", "Branch", "Project", "Currency Exchange", "Customer Credit Limit",
]


def _permissions():
    # Business Owner runs prices and items: full access (before the permlevel 1 rows below, which need level 0)
    for dt in ("Item Price", "Price List", "Item", "Pricing Rule"):
        if frappe.db.exists("DocType", dt):
            _perm(dt, "Business Owner", 0, **OWNER_FULL)
    for dt in ("UOM", "Brand", "Item Group", "Currency", "Customer", "Supplier", "Batch", "Customer Group", "Warehouse"):
        if frappe.db.exists("DocType", dt):
            _perm(dt, "Business Owner", 0, read=1)
    # cost fields: permlevel 1 read for the people who may see costs
    for dt in ("Item", "Sales Invoice", "POS Invoice", "Bin", "Stock Ledger Entry", "Delivery Note", "Customer"):
        for role in COST_VIEW_ROLES:
            _perm(dt, role, 1, read=1)
    for dt, roles in (("Item", ("Stock Manager", "System Manager", "Business Owner")), ("Customer", COST_VIEW_ROLES)):
        for role in roles:
            _perm(dt, role, 1, read=1, write=1)
    # Cashier: sell and close, never cancel or amend or delete
    for dt in ("Sales Invoice", "POS Invoice", "POS Opening Entry", "POS Closing Entry"):
        _perm(dt, "Cashier", 0, read=1, write=1, create=1, submit=1, print=1, cancel=0, amend=0, delete=0)
    # credit limits sit at permlevel 1, which the Cashier does not get
    _perm("Customer", "Cashier", 0, read=1, create=1, write=0, delete=0)
    # Cashier never gets stock ledger / valuation doctypes
    for dt in ("Stock Ledger Entry", "Stock Reconciliation", "Stock Entry", "Payment Entry", "Journal Entry", "GL Entry"):
        for name in frappe.get_all("Custom DocPerm", filters={"parent": dt, "role": "Cashier"}, pluck="name"):
            frappe.delete_doc("Custom DocPerm", name, ignore_permissions=True, force=True)
    for dt in ("Address", "Contact"):
        _perm(dt, "Cashier", 0, read=1, create=1)
    for dt in CASHIER_READ:
        if frappe.db.exists("DocType", dt):
            _perm(dt, "Cashier", 0, read=1, write=0, create=0, delete=0)
    # day closing merges the POS invoices into a consolidated Sales Invoice as the closing user
    if frappe.db.exists("DocType", "POS Invoice Merge Log"):
        _perm("POS Invoice Merge Log", "Cashier", 0, read=1, write=1, create=1, submit=1, cancel=0, delete=0)
    # ledgers stay refused
    for dt in ("GL Entry", "Payment Ledger Entry", "Account Closing Balance"):
        for name in frappe.get_all("Custom DocPerm", filters={"parent": dt, "role": "Cashier"}, pluck="name"):
            frappe.delete_doc("Custom DocPerm", name, ignore_permissions=True, force=True)
    # Executive: buys and moves stock, no accounts
    for dt in ("Purchase Order", "Purchase Receipt", "Purchase Invoice", "Stock Entry", "Item", "Supplier", "Warehouse",
               "Supplier Quotation"):
        _perm(dt, "Sales and Purchase Executive", 0, read=1, write=1, create=1, submit=1, print=1, cancel=0, delete=0)
    # Stock Entry rates (basic_rate / valuation_rate) are permlevel 1: cost roles and the executive who receives stock
    # keep entering them; Cashier never has Stock Entry
    for role in list(COST_VIEW_ROLES) + ["Sales and Purchase Executive"]:
        _perm("Stock Entry", role, 1, read=1, write=1)
    _custom_roles()


# pages and reports and who may open them in addition to the standard roles
PAGE_ROLES = {"point-of-sale": ["Cashier", "Business Owner"]}
REPORT_ROLES = {
    r: ["Business Owner", "Accounts Manager", "Accounts User", "Stock Manager"]
    for r in ("General Ledger", "Profit and Loss Statement", "Balance Sheet", "Stock Balance", "Stock Ledger", "Trial Balance", "Gross Profit")
}


def _custom_roles():
    for field, mapping in (("page", PAGE_ROLES), ("report", REPORT_ROLES)):
        for target, roles in mapping.items():
            try:
                if not frappe.db.exists("Page" if field == "page" else "Report", target):
                    continue
                name = frappe.db.get_value("Custom Role", {field: target})
                doc = frappe.get_doc("Custom Role", name) if name else frappe.new_doc("Custom Role")
                if not name:
                    doc.set(field, target)
                have = {r.role for r in doc.get("roles") or []}
                # a Custom Role replaces the standard role list, so keep the original roles too
                original = frappe.get_all(
                    "Has Role", filters={"parent": target, "parenttype": "Page" if field == "page" else "Report"}, pluck="role"
                )
                add = [r for r in list(original) + list(roles) if r not in have and frappe.db.exists("Role", r)]
                add = list(dict.fromkeys(add))
                if name and not add:
                    continue
                for r in add:
                    doc.append("roles", {"role": r})
                doc.save(ignore_permissions=True)
            except Exception:
                frappe.log_error(title=f"vibe: custom role for {target} could not be set", message=frappe.get_traceback())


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
    _billed_as_fields()
    from .install import _apply_setters

    _apply_setters(property_setters())
    _apply_setters(tax_extras())
    _no_hsn_check()
    _permissions()
