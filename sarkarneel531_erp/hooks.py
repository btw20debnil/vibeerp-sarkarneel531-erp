app_name = "sarkarneel531_erp"
app_title = "Sarkarneel531 Erp"
app_publisher = "Neel Sarkar"
app_description = "Neel Sarkar customisations"
app_email = "sarkarneel531@gmail.com"
app_license = "mit"
required_apps = ["erpnext"]


def _vp_list(v):
    return [v] if isinstance(v, str) else list(v or [])


def _vp_add(have, *more):
    out = _vp_list(have)
    return out + [m for m in more if m not in out]


# Added by Viberp: setup that every site with this app gets.
after_install = ["sarkarneel531_erp.setup.install.after_migrate"]
after_migrate = ["sarkarneel531_erp.setup.install.after_migrate"]
doc_events = {}
doctype_js = {}
doctype_list_js = {}
app_include_js = []
app_include_css = []
permission_query_conditions = {}
has_permission = {}

after_install = _vp_add(after_install, 'sarkarneel531_erp.vibe_parts.item_alias.setup')
after_migrate = _vp_add(after_migrate, 'sarkarneel531_erp.vibe_parts.item_alias.setup')
# last: the barcode box stays hidden on Sales Invoice and Purchase Invoice
after_install = _vp_add(after_install, 'sarkarneel531_erp.vibe_parts.hide_barcode.apply')
after_migrate = _vp_add(after_migrate, 'sarkarneel531_erp.vibe_parts.hide_barcode.apply')
# the "accepted by" mark and In transit / Received status on a store-to-store sales invoice
after_install = _vp_add(after_install, 'sarkarneel531_erp.vibe_parts.store_transfer.setup')
after_migrate = _vp_add(after_migrate, 'sarkarneel531_erp.vibe_parts.store_transfer.setup')
# the Store column (accounting dimension) in the General Ledger
after_install = _vp_add(after_install, 'sarkarneel531_erp.vibe_parts.store_dimension.setup')
after_migrate = _vp_add(after_migrate, 'sarkarneel531_erp.vibe_parts.store_dimension.setup')
# the "Only for store" field on a Customer and "Sold only at store" on an Item Group
after_install = _vp_add(after_install, 'sarkarneel531_erp.vibe_parts.store_masters.setup')
after_migrate = _vp_add(after_migrate, 'sarkarneel531_erp.vibe_parts.store_masters.setup')
# the inter-store entry fields on a Journal Entry; then the entries for credit invoices made before they existed
after_install = _vp_add(after_install, 'sarkarneel531_erp.vibe_parts.inter_store.setup')
after_migrate = _vp_add(after_migrate, 'sarkarneel531_erp.vibe_parts.inter_store.setup')

# alias rows are never repeated: cleaned once on migrate, and for every new item
after_install = _vp_add(after_install, 'sarkarneel531_erp.vibe_parts.item_alias.dedupe_rows')
after_migrate = _vp_add(after_migrate, 'sarkarneel531_erp.vibe_parts.item_alias.dedupe_rows')
# "Billed as" is grey like Amount, so Tab skips it
after_install = _vp_add(after_install, 'sarkarneel531_erp.vibe_parts.billed_as_readonly.apply')
after_migrate = _vp_add(after_migrate, 'sarkarneel531_erp.vibe_parts.billed_as_readonly.apply')

# --- POS closing, sales entry screen, enter key ---
for _dt, _ev, _fn in [
    ("POS Closing Entry", "validate", "sarkarneel531_erp.vibe_parts.pos_closing.validate"),
    ("Item", "validate", "sarkarneel531_erp.vibe_parts.item_alias.fill"),
    ("Item", "after_insert", "sarkarneel531_erp.vibe_parts.item_alias.dedupe_new_item"),
    ("POS Profile", "validate", "sarkarneel531_erp.vibe_parts.walk_in.on_profile"),
    ("POS Invoice", "before_validate", "sarkarneel531_erp.vibe_parts.walk_in.on_invoice"),
    ("Sales Invoice", "before_validate", "sarkarneel531_erp.vibe_parts.walk_in.on_invoice"),
]:
    doc_events.setdefault(_dt, {})[_ev] = _vp_add(doc_events.get(_dt, {}).get(_ev), _fn)

# vibe_keys4.js, vibe_item_names2.js and vibe_stock_query2.js load once, through app_include_js below
for _dt, _path in [("Sales Invoice", "public/js/vibe_sales_entry.js"), ("Sales Invoice", "public/js/vibe_credit_store2.js"),
                   ("Purchase Order", "public/js/vibe_purchase_store.js"), ("Purchase Invoice", "public/js/vibe_purchase_store.js"),
                   # the customer's last rate for an item fills in the rate
                   ("Sales Order", "public/js/vibe_last_rate.js"), ("Sales Invoice", "public/js/vibe_last_rate.js"),
                   ]:
    doctype_js[_dt] = _vp_add(doctype_js.get(_dt), _path)

# The Stock Query button and Alt+S on the bill forms come from vibe_stock_query2.js (app_include_js).
# "Billed as" is filled by vibe_item_names2.js (and by vibe_alias_lines5.js when an other-name line is picked).
# The alias side panel's script is not loaded (the owner had the panel removed).

# --- Stock Query, no tax on screens, item box and Billed as ---
app_include_js = _vp_add(
    app_include_js,
    "/assets/sarkarneel531_erp/js/vibe_auto_refresh.js",
    # the Item box on every document searches 80 ms after the last key (Frappe waits 500 ms); Tab picks the highlighted item
    "/assets/sarkarneel531_erp/js/vibe_fast_item_search.js",
    # an empty Item box (every item) opens at once: the list is drawn as it is scrolled
    "/assets/sarkarneel531_erp/js/vibe_item_list_fast.js",
    "/assets/sarkarneel531_erp/js/vibe_item_list_look.js",
    "/assets/sarkarneel531_erp/js/vibe_item_type_guard.js",
    "/assets/sarkarneel531_erp/js/vibe_customer_card.js",
    # Sales Order and Sales Invoice: the "Sales history" switch and its panel (past sales of the item the cursor is on)
    "/assets/sarkarneel531_erp/js/vibe_item_history.js",
    "/assets/sarkarneel531_erp/js/vibe_journal_ledger.js",
    # the item line being typed stays at one level on screen and the page moves under it (Tally style)
    "/assets/sarkarneel531_erp/js/vibe_keep_line_level.js",
    "/assets/sarkarneel531_erp/js/vibe_item_names2.js",
    "/assets/sarkarneel531_erp/js/vibe_stock_query2.js",
    "/assets/sarkarneel531_erp/js/vibe_keys4.js",
    "/assets/sarkarneel531_erp/js/vibe_keep_typed.js",
    "/assets/sarkarneel531_erp/js/vibe_order_dates.js",
    "/assets/sarkarneel531_erp/js/vibe_hide_closed_links.js",
    "/assets/sarkarneel531_erp/js/vibe_backspace_edit.js",
    "/assets/sarkarneel531_erp/js/vibe_item_all.js",
    "/assets/sarkarneel531_erp/js/vibe_no_tax.js",
    "/assets/sarkarneel531_erp/js/vibe_name_once.js",
    "/assets/sarkarneel531_erp/js/vibe_item_list_once.js",
    "/assets/sarkarneel531_erp/js/vibe_item_quick_entry.js",
    "/assets/sarkarneel531_erp/js/vibe_item_search.js",
    "/assets/sarkarneel531_erp/js/vibe_alias_lines5.js",
    # the small corner pop-ups: only Saved, Submitted, Cancelled, errors and warnings stay
    "/assets/sarkarneel531_erp/js/vibe_quiet_alerts.js",
)
app_include_css = _vp_add(app_include_css, "/assets/sarkarneel531_erp/css/vibe_no_tax.css")

permission_query_conditions["Item Price"] = "sarkarneel531_erp.vibe_parts.cost_guard.item_price_conditions"
has_permission["Item Price"] = "sarkarneel531_erp.vibe_parts.cost_guard.item_price_has_permission"
# a store user sees only their own store's purchase invoices
permission_query_conditions["Purchase Invoice"] = "sarkarneel531_erp.vibe_parts.store_scope.invoice_conditions"
has_permission["Purchase Invoice"] = "sarkarneel531_erp.vibe_parts.store_scope.invoice_has_permission"
# and RG Shop-1 / RG Panel users only their own store's sales invoices (RG Spare and managers see all)
permission_query_conditions["Sales Invoice"] = "sarkarneel531_erp.vibe_parts.sales_scope.invoice_conditions"
has_permission["Sales Invoice"] = "sarkarneel531_erp.vibe_parts.sales_scope.invoice_has_permission"
# and only their own store's stock quantities (the Bin list; the Alt+S Stock Query follows the same rule)
permission_query_conditions["Bin"] = "sarkarneel531_erp.vibe_parts.stock_scope.bin_conditions"
has_permission["Bin"] = "sarkarneel531_erp.vibe_parts.stock_scope.bin_has_permission"
# and only the journal entries that have a row on their own store (the transfer entry, not RG Spare's matching one)
permission_query_conditions["Journal Entry"] = "sarkarneel531_erp.vibe_parts.journal_scope.entry_conditions"
has_permission["Journal Entry"] = "sarkarneel531_erp.vibe_parts.journal_scope.entry_has_permission"
for _dt, _ev, _fn in [
    ("User", "validate", "sarkarneel531_erp.vibe_parts.cost_guard.apply_role_profile"),
    ("Sales Order", "before_validate", "sarkarneel531_erp.vibe_parts.order_dates.fill_delivery_date"),
    ("Purchase Order", "before_validate", "sarkarneel531_erp.vibe_parts.order_dates.fill_delivery_date"),
    ("Sales Invoice", "before_validate", "sarkarneel531_erp.vibe_parts.item_alias.carry_billed_as"),
    ("POS Invoice", "before_validate", "sarkarneel531_erp.vibe_parts.item_alias.pos_billed_as_from_map"),
    ("Sales Invoice", "before_validate", "sarkarneel531_erp.vibe_parts.item_alias.pos_billed_as_from_map"),
    ("Sales Invoice", "before_save", "sarkarneel531_erp.vibe_parts.item_alias.pos_billed_as_from_map"),
    ("POS Invoice", "before_save", "sarkarneel531_erp.vibe_parts.item_alias.pos_billed_as_from_map"),
    ("Item", "before_validate", "sarkarneel531_erp.vibe_parts.name_once.fill_item_name"),
    ("Item", "before_insert", "sarkarneel531_erp.vibe_parts.name_once.fill_item_name"),
]:
    doc_events.setdefault(_dt, {})[_ev] = _vp_add(doc_events.get(_dt, {}).get(_ev), _fn)

# --- Purchases: a store user buys for their own store (set before the cost centre follows the warehouse, below) ---
# then: stock into RG Shop-1 comes only from RG Spare
for _dt in ["Purchase Order", "Purchase Invoice"]:
    doc_events.setdefault(_dt, {})["before_validate"] = _vp_add(
        doc_events.get(_dt, {}).get("before_validate"),
        "sarkarneel531_erp.vibe_parts.purchase_store.apply",
        "sarkarneel531_erp.vibe_parts.store_transfer.only_from_sender",
    )

# --- One lump-sum payment clears the oldest invoices first ---
doc_events.setdefault("Payment Entry", {})["before_validate"] = _vp_add(
    doc_events.get("Payment Entry", {}).get("before_validate"),
    "sarkarneel531_erp.vibe_parts.payment_fifo.apply",
)

# --- Store-wise profit: cost centre follows the store warehouse on every line ---
for _dt in ["Sales Invoice", "POS Invoice", "Delivery Note", "Purchase Invoice", "Purchase Receipt"]:
    doc_events.setdefault(_dt, {})["before_validate"] = _vp_add(
        doc_events.get(_dt, {}).get("before_validate"),
        "sarkarneel531_erp.vibe_parts.store_cost_centre.set_store_cost_centre",
    )

# --- Credit sale: stock leaves the user's store, profit counts there; then what a RG Shop-1 / RG Panel customer owes
#     is kept in RG Spare's ledger (the invoice says "Sold at RG Panel", and its Store column too) ---
doc_events["Sales Invoice"]["before_validate"] = _vp_add(
    doc_events["Sales Invoice"]["before_validate"],
    "sarkarneel531_erp.vibe_parts.credit_sale_store.apply",
    "sarkarneel531_erp.vibe_parts.customer_ledger_store.apply",
)

# --- One credit limit for a customer across all stores: the block message names the limit, what is owed and the stores ---
for _dt in ["Sales Invoice", "Sales Order"]:
    doc_events.setdefault(_dt, {})["before_submit"] = _vp_add(
        doc_events.get(_dt, {}).get("before_submit"),
        "sarkarneel531_erp.vibe_parts.credit_limit_message.check",
    )

# --- Store to store: In transit when sent, back to In transit if the accepting purchase invoice is cancelled ---
doc_events["Sales Invoice"]["on_submit"] = _vp_add(
    doc_events["Sales Invoice"].get("on_submit"), "sarkarneel531_erp.vibe_parts.store_transfer.mark_sent",
)
doc_events["Purchase Invoice"]["on_cancel"] = _vp_add(
    doc_events["Purchase Invoice"].get("on_cancel"), "sarkarneel531_erp.vibe_parts.store_transfer.mark_back",
)

# --- Billed as is never empty ---
for _dt in ["Quotation", "Sales Order", "Delivery Note", "Sales Invoice", "POS Invoice",
            "Purchase Order", "Purchase Receipt", "Purchase Invoice"]:
    doc_events.setdefault(_dt, {})["validate"] = _vp_add(
        doc_events.get(_dt, {}).get("validate"),
        "sarkarneel531_erp.vibe_parts.billed_as_default.fill",
    )

# --- Upload items / Delete items buttons, and the small Add Item pop-up, on the item list ---
doctype_list_js["Item"] = _vp_add(
    doctype_list_js.get("Item"),
    "public/js/vibe_item_upload_list.js",
    "public/js/vibe_item_delete_list.js",
    "public/js/vibe_item_add_list.js",
)

# --- Import customers / Import suppliers buttons (the same file serves both lists) ---
doctype_list_js["Customer"] = _vp_add(doctype_list_js.get("Customer"), "public/js/vibe_party_import_list.js")
doctype_list_js["Supplier"] = _vp_add(doctype_list_js.get("Supplier"), "public/js/vibe_party_import_list.js")

# --- Accept from Store (RG Shop-1 only) on the Purchase Invoice list ---
doctype_list_js["Purchase Invoice"] = _vp_add(
    doctype_list_js.get("Purchase Invoice"),
    "public/js/vibe_accept_store_list2.js",
)

# --- In transit / Received on the Sales Invoice list ---
doctype_list_js["Sales Invoice"] = _vp_add(
    doctype_list_js.get("Sales Invoice"),
    "public/js/vibe_transfer_status_list.js",
)

# --- Main group on Item ---
doc_events.setdefault("Item", {})["validate"] = _vp_add(
    doc_events.get("Item", {}).get("validate"),
    "sarkarneel531_erp.vibe_parts.main_group.fill",
)
doc_events.setdefault("Item Group", {})["on_update"] = _vp_add(
    doc_events.get("Item Group", {}).get("on_update"),
    "sarkarneel531_erp.vibe_parts.main_group.on_group_update",
)
doctype_js["Item"] = _vp_add(doctype_js.get("Item"), "public/js/vibe_main_group.js")

# --- Customers are one common list for every store; a customer can be marked for one store, and a product line can be
#     kept for one store. RG Spare, the owner and managers see everything. ---
for _dt in ["Quotation", "Sales Order", "Delivery Note", "Sales Invoice", "POS Invoice",
            "Purchase Order", "Purchase Receipt", "Purchase Invoice"]:
    doc_events.setdefault(_dt, {})["validate"] = _vp_add(
        doc_events.get(_dt, {}).get("validate"),
        "sarkarneel531_erp.vibe_parts.store_masters.check_items",
    )

# --- Inter-store entries: the store sends a credit invoice or credit note with the Submit button in its General Ledger; that makes two linked entries (one in the store:
#     due from RG Spare; one in RG Spare: payable to the store); cancelling the invoice cancels them; only an
#     Accounts Manager can cancel such an entry by hand ---
doc_events["Sales Invoice"]["on_cancel"] = _vp_add(
    doc_events["Sales Invoice"].get("on_cancel"), "sarkarneel531_erp.vibe_parts.inter_store.on_invoice_cancel",
)
doc_events.setdefault("Journal Entry", {})["before_cancel"] = _vp_add(
    doc_events.get("Journal Entry", {}).get("before_cancel"), "sarkarneel531_erp.vibe_parts.inter_store.guard_cancel",
)

# --- Store admins: a RG Shop-1 / RG Panel admin makes and sees only their own store's users ---
after_migrate = _vp_add(after_migrate, 'sarkarneel531_erp.vibe_parts.store_admin.setup')
permission_query_conditions["User"] = "sarkarneel531_erp.vibe_parts.store_admin.user_conditions"
has_permission["User"] = "sarkarneel531_erp.vibe_parts.store_admin.user_has_permission"
for _ev, _fn in [("validate", "sarkarneel531_erp.vibe_parts.store_admin.check_roles"),
                 ("after_insert", "sarkarneel531_erp.vibe_parts.store_admin.copy_limits")]:
    doc_events.setdefault("User", {})[_ev] = _vp_add(doc_events.get("User", {}).get(_ev), _fn)

# --- Suppliers: a RG Shop-1 / RG Panel login adds any supplier but sees only its own store's; RG Spare sees all ---
after_migrate = _vp_add(after_migrate, 'sarkarneel531_erp.vibe_parts.supplier_scope.setup')

# --- A list of bills opens on the login's own company (RG Spare can switch the Company filter to see the others) ---
for _dt in ["Purchase Invoice", "Sales Invoice", "Purchase Order", "Sales Order", "Journal Entry", "Payment Entry",
            "Stock Entry", "Delivery Note", "Purchase Receipt"]:
    doctype_list_js[_dt] = _vp_add(doctype_list_js.get(_dt), "public/js/vibe_default_company_list.js")

# --- The full Item form saves without an alias (an empty alias row is dropped before the check) ---
doctype_js["Item"] = _vp_add(doctype_js.get("Item"), "public/js/vibe_item_blank_alias.js")

# --- Common and separate masters: which stores share items, customers and suppliers is set on each Company ("Common with
#     other stores"). A RG Shop-1 / RG Panel login sees its own records and those shared with it; RG Spare opens on its own
#     and picks another store (or all) with the Store box on the list. Replaces the earlier supplier and customer rules. ---
after_migrate = _vp_add(after_migrate, 'sarkarneel531_erp.vibe_parts.store_sharing.setup')
# last, so the Company boxes (made by store_sharing / company_stores) exist: the store settings of RG Spare
after_install = _vp_add(after_install, 'sarkarneel531_erp.vibe_parts.store_settings.setup')
after_migrate = _vp_add(after_migrate, 'sarkarneel531_erp.vibe_parts.store_settings.setup')
for _dt, _p in [("Customer", "customer"), ("Supplier", "supplier"), ("Item", "item"), ("Item Group", "item_group")]:
    permission_query_conditions[_dt] = f"sarkarneel531_erp.vibe_parts.store_sharing.{_p}_conditions"
    has_permission[_dt] = f"sarkarneel531_erp.vibe_parts.store_sharing.{_p}_has_permission"
for _dt in ["Customer", "Supplier"]:
    doc_events.setdefault(_dt, {})["before_insert"] = _vp_add(doc_events.get(_dt, {}).get("before_insert"),
                                                              "sarkarneel531_erp.vibe_parts.store_sharing.mark_store")
    doctype_list_js[_dt] = _vp_add(doctype_list_js.get(_dt), "public/js/vibe_store_picker_list.js")
doctype_list_js["Item"] = _vp_add(doctype_list_js.get("Item"), "public/js/vibe_store_picker_list.js")

# --- Purchase bills: the Supplier box offers the suppliers of the bill's company ---
for _dt in ["Purchase Invoice", "Purchase Order", "Purchase Receipt"]:
    doctype_js[_dt] = _vp_add(doctype_js.get(_dt), "public/js/vibe_supplier_by_company.js")

# --- Link boxes (pick-lists) of Item, Customer and Supplier show the login's own store's records by default ---
override_whitelisted_methods = dict(globals().get("override_whitelisted_methods") or {})
override_whitelisted_methods["frappe.desk.search.search_link"] = "sarkarneel531_erp.vibe_parts.store_sharing.search_link"

# --- Update Stock (Purchase Invoice) and Maintain Stock (Item) are ticked to start with ---
after_migrate = _vp_add(after_migrate, 'sarkarneel531_erp.vibe_parts.stock_defaults.setup')
after_install = _vp_add(after_install, 'sarkarneel531_erp.vibe_parts.order_dates.hide_delivery_date')
after_migrate = _vp_add(after_migrate, 'sarkarneel531_erp.vibe_parts.order_dates.hide_delivery_date')

# --- Old Customer Payment / Supplier Payment doctypes are removed on migrate ---
after_migrate = _vp_add(after_migrate, 'sarkarneel531_erp.vibe_parts.remove_old_payments.cleanup')

# --- A store that buys from the head store has that one supplier only ---
doc_events.setdefault("Supplier", {})["before_insert"] = _vp_add(doc_events.get("Supplier", {}).get("before_insert"),
                                                                 "sarkarneel531_erp.vibe_parts.store_transfer.only_head_supplier")

# --- General Ledger: Voucher Type filter ---
app_include_js = _vp_add(app_include_js, "/assets/sarkarneel531_erp/js/vibe_gl_voucher_type2.js")
override_whitelisted_methods["frappe.desk.query_report.run"] = "sarkarneel531_erp.vibe_parts.report_filters.run"

# --- Selling items that have no cost yet (negative stock) goes through at nil cost ---
for _dt in ["Sales Invoice", "POS Invoice", "Delivery Note"]:
    doc_events.setdefault(_dt, {})["before_validate"] = _vp_add(doc_events.get(_dt, {}).get("before_validate"),
                                                                "sarkarneel531_erp.vibe_parts.negative_stock.apply")


# every script of this app is loaded with its file time in the address, so a changed file is always fetched afresh
def _vp_tag(url):
    import os

    if not url.startswith(("/assets/sarkarneel531_erp/js/", "/assets/sarkarneel531_erp/css/")):
        return url
    path = url.split("?")[0].replace("/assets/sarkarneel531_erp/", "")
    try:
        stamp = int(os.path.getmtime(os.path.join(os.path.dirname(__file__), "public", path)))
    except OSError:
        return url
    return f"{url.split('?')[0]}?v={stamp}"


app_include_js = [_vp_tag(u) for u in _vp_list(app_include_js)]
app_include_css = [_vp_tag(u) for u in _vp_list(app_include_css)]

# a new, empty site is set up by itself (companies, settings, store logins): last of all, when everything else is in place
after_sync = ["sarkarneel531_erp.vibe_parts.first_setup.auto"]
after_migrate = _vp_add(after_migrate, "sarkarneel531_erp.vibe_parts.first_setup.auto")

# a new, moved or deleted item group: every store login's list of allowed groups is worked out again
for _ev in ("after_insert", "on_update", "after_rename", "after_delete"):
    doc_events.setdefault("Item Group", {})[_ev] = _vp_add(
        doc_events.get("Item Group", {}).get(_ev), "sarkarneel531_erp.vibe_parts.group_cache.forget"
    )

# --- The last gaps between the stores: item prices, contacts, addresses and reports (store_walls.py) ---
permission_query_conditions["Item Price"] = _vp_add(permission_query_conditions.get("Item Price"), "sarkarneel531_erp.vibe_parts.store_walls.item_price_conditions")
has_permission["Item Price"] = _vp_add(has_permission.get("Item Price"), "sarkarneel531_erp.vibe_parts.store_walls.item_price_has_permission")
for _dt, _p in [("Contact", "contact"), ("Address", "address")]:
    permission_query_conditions[_dt] = _vp_add(permission_query_conditions.get(_dt), f"sarkarneel531_erp.vibe_parts.store_walls.{_p}_conditions")
    has_permission[_dt] = _vp_add(has_permission.get(_dt), "sarkarneel531_erp.vibe_parts.store_walls.party_record_has_permission")
override_whitelisted_methods["frappe.desk.query_report.export_query"] = "sarkarneel531_erp.vibe_parts.store_walls.export_query"

# an order has no delivery date here, so the list never calls it Overdue
doctype_list_js["Sales Order"] = _vp_add(doctype_list_js.get("Sales Order"), "public/js/vibe_no_overdue_list.js")

# --- A Description box on order and invoice lines; no Unit or Warehouse column on Purchase Orders (line_description.py) ---
after_install = _vp_add(after_install, "sarkarneel531_erp.vibe_parts.line_description.setup")
after_migrate = _vp_add(after_migrate, "sarkarneel531_erp.vibe_parts.line_description.setup")
for _dt in ("Sales Order", "Sales Invoice", "Purchase Order", "Purchase Invoice"):
    doc_events.setdefault(_dt, {})["before_validate"] = _vp_add(
        doc_events.get(_dt, {}).get("before_validate"), "sarkarneel531_erp.vibe_parts.line_description.copy_description"
    )

# --- Store admins rename their own store's items (item_rename.py) ---
for _ev in ("before_rename", "after_rename"):
    doc_events.setdefault("Item", {})[_ev] = _vp_add(doc_events.get("Item", {}).get(_ev), f"sarkarneel531_erp.vibe_parts.item_rename.{_ev}")

# the hidden Payment Due Date follows the invoice date (order_dates.py)
for _dt in ("Sales Invoice", "Purchase Invoice", "POS Invoice"):
    doc_events.setdefault(_dt, {})["before_validate"] = _vp_add(
        doc_events.get(_dt, {}).get("before_validate"), "sarkarneel531_erp.vibe_parts.order_dates.fill_due_date"
    )

# --- What the stores see and may do: no Assets / Manufacturing / Projects / Delivery Note; invoices for sales and purchase
# users (store_menus.py) ---
after_install = _vp_add(after_install, "sarkarneel531_erp.vibe_parts.store_menus.setup")
after_migrate = _vp_add(after_migrate, "sarkarneel531_erp.vibe_parts.store_menus.setup")
doc_events.setdefault("User", {})["before_insert"] = _vp_add(doc_events.get("User", {}).get("before_insert"),
                                                             "sarkarneel531_erp.vibe_parts.store_menus.new_user")
doctype_js["User"] = _vp_add(doctype_js.get("User"), "public/js/vibe_user_store_admin.js")
# the menus follow the roles, last of the User checks (store_menus.set_menus)
doc_events.setdefault("User", {})["validate"] = _vp_add(doc_events.get("User", {}).get("validate"), "sarkarneel531_erp.vibe_parts.store_menus.set_menus")

# --- Notes and Description on a customer, shown under the customer on invoices and orders (customer_notes.py) ---
after_install = _vp_add(after_install, "sarkarneel531_erp.vibe_parts.customer_notes.setup")
after_migrate = _vp_add(after_migrate, "sarkarneel531_erp.vibe_parts.customer_notes.setup")

# --- Journal Entry like Tally: one Ledger box per line (journal_ledger.py) ---
after_install = _vp_add(after_install, "sarkarneel531_erp.vibe_parts.journal_ledger.setup")
after_migrate = _vp_add(after_migrate, "sarkarneel531_erp.vibe_parts.journal_ledger.setup")
doc_events.setdefault("Journal Entry", {})["before_validate"] = _vp_add(doc_events.get("Journal Entry", {}).get("before_validate"),
                                                                       "sarkarneel531_erp.vibe_parts.journal_ledger.fill")
# loaded on every page (not only the form): F5 / F6 / F7 also work on the Journal Entry list

# --- Payment (F5) / Receive (F6) vouchers kept as Payment Entries, one per line, sharing a voucher number (tally_voucher.py) ---
after_install = _vp_add(after_install, "sarkarneel531_erp.vibe_parts.tally_voucher.setup")
after_migrate = _vp_add(after_migrate, "sarkarneel531_erp.vibe_parts.tally_voucher.setup")
doc_events.setdefault("Payment Entry", {})["before_validate"] = _vp_add(
    doc_events.get("Payment Entry", {}).get("before_validate"),
    "sarkarneel531_erp.vibe_parts.tally_voucher.set_number",
    "sarkarneel531_erp.vibe_parts.tally_voucher.set_type",
)
# every Payment Entry gets a voucher number when it is made, however it is made (PV / RV / CV)
doc_events["Payment Entry"]["before_insert"] = _vp_add(doc_events["Payment Entry"].get("before_insert"),
                                                       "sarkarneel531_erp.vibe_parts.tally_voucher.set_number")
doctype_list_js["Payment Entry"] = _vp_add(doctype_list_js.get("Payment Entry"), "public/js/vibe_payment_entry_list.js")
# the money buttons on the Payment Entry, Sales Invoice and Purchase Invoice lists
app_include_js = _vp_add(app_include_js, _vp_tag("/assets/sarkarneel531_erp/js/vibe_money_buttons.js"))

# --- Store Transaction: a store sends money to the head, the head receives it (store_transaction.py) ---
after_install = _vp_add(after_install, "sarkarneel531_erp.vibe_parts.store_transaction.setup")
after_migrate = _vp_add(after_migrate, "sarkarneel531_erp.vibe_parts.store_transaction.setup")
for _ev, _fn in (("before_cancel", "before_cancel"), ("on_cancel", "on_cancel"), ("on_submit", "on_submit")):
    doc_events.setdefault("Payment Entry", {})[_ev] = _vp_add(doc_events.get("Payment Entry", {}).get(_ev),
                                                              f"sarkarneel531_erp.vibe_parts.store_transaction.{_fn}")

# --- Stores are parties in each other's books (RG Panel a Supplier in RG Spare, RG Spare a Customer in RG Panel): what
#     is left on the old Current Accounts is moved onto the parties once, then those accounts are switched off ---
after_migrate = _vp_add(after_migrate, 'sarkarneel531_erp.vibe_parts.inter_store.move_old_balances')

# --- quantities are whole numbers: 1, not 1.000 (whole_qty.py; vibe_whole_qty.js does the same in reports) ---
after_install = _vp_add(after_install, "sarkarneel531_erp.vibe_parts.whole_qty.setup")
after_migrate = _vp_add(after_migrate, "sarkarneel531_erp.vibe_parts.whole_qty.setup")
app_include_js = _vp_add(app_include_js, _vp_tag("/assets/sarkarneel531_erp/js/vibe_whole_qty.js"))

# --- money cannot go negative: cash / bank accounts get ERPNext's "Balance must be Debit", paying more than is there is
#     refused with a clear message (no_negative_cash.py) ---
after_install = _vp_add(after_install, "sarkarneel531_erp.vibe_parts.no_negative_cash.setup")
after_migrate = _vp_add(after_migrate, "sarkarneel531_erp.vibe_parts.no_negative_cash.setup")
for _dt, _ev, _fn in (("Payment Entry", "before_submit", "payment_entry"), ("Journal Entry", "before_submit", "journal_entry"),
                      ("Account", "before_insert", "account"), ("Account", "validate", "account")):
    doc_events.setdefault(_dt, {})[_ev] = _vp_add(doc_events.get(_dt, {}).get(_ev),
                                                  f"sarkarneel531_erp.vibe_parts.no_negative_cash.{_fn}")

# --- Sales Invoice list: "Excel" > Import / Export in the Tally sales register layout (sales_xls.py) ---
after_install = _vp_add(after_install, "sarkarneel531_erp.vibe_parts.sales_xls.setup")
after_migrate = _vp_add(after_migrate, "sarkarneel531_erp.vibe_parts.sales_xls.setup")
doctype_list_js["Sales Invoice"] = _vp_add(doctype_list_js.get("Sales Invoice"), "public/js/vibe_sales_xls.js")

# --- Purchase Invoice list: Excel > Import / Export in the Tally Purchase Register layout (purchase_xls.py) ---
after_install = _vp_add(after_install, "sarkarneel531_erp.vibe_parts.purchase_xls.setup")
after_migrate = _vp_add(after_migrate, "sarkarneel531_erp.vibe_parts.purchase_xls.setup")
doctype_list_js["Purchase Invoice"] = _vp_add(doctype_list_js.get("Purchase Invoice"), "public/js/vibe_purchase_xls.js")
