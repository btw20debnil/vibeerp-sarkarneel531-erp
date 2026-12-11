app_name = "sarkarneel531_erp"
app_title = "Sarkarneel531 Erp"
app_publisher = "Neel Sarkar"
app_description = "Neel Sarkar customisations"
app_email = "sarkarneel531@gmail.com"
app_license = "mit"

# Added by Viberp: setup that every site with this app gets.
after_install = "sarkarneel531_erp.setup.install.after_migrate"
after_migrate = "sarkarneel531_erp.setup.install.after_migrate"


# --- Viberp ready-made parts (installed by code; edit the parts, not this section) ---
def _vp_list(v):
    return [v] if isinstance(v, str) else list(v or [])


def _vp_add(have, *more):
    out = _vp_list(have)
    return out + [m for m in more if m not in out]


try:
    after_install
except NameError:
    after_install = []
try:
    after_migrate
except NameError:
    after_migrate = []
try:
    doc_events
except NameError:
    doc_events = {}
try:
    doctype_js
except NameError:
    doctype_js = {}
after_install = _vp_add(after_install, *['sarkarneel531_erp.vibe_parts.item_alias.setup', 'sarkarneel531_erp.vibe_parts.walk_in.setup'])
after_migrate = _vp_add(after_migrate, *['sarkarneel531_erp.vibe_parts.item_alias.setup', 'sarkarneel531_erp.vibe_parts.walk_in.setup'])
doc_events = {k: dict(v) for k, v in (doc_events or {}).items()}
for _dt, _ev, _fn in [('Item', 'validate', 'sarkarneel531_erp.vibe_parts.item_alias.fill'), ('POS Profile', 'validate', 'sarkarneel531_erp.vibe_parts.walk_in.on_profile'), ('POS Invoice', 'before_validate', 'sarkarneel531_erp.vibe_parts.walk_in.on_invoice'), ('Sales Invoice', 'before_validate', 'sarkarneel531_erp.vibe_parts.walk_in.on_invoice')]:
    doc_events.setdefault(_dt, {})[_ev] = _vp_add(doc_events.get(_dt, {}).get(_ev), _fn)
doctype_js = dict(doctype_js or {})
for _dt, _path in [('Quotation', 'public/js/vibe_item_alias.js'), ('Sales Order', 'public/js/vibe_item_alias.js'), ('Delivery Note', 'public/js/vibe_item_alias.js'), ('Sales Invoice', 'public/js/vibe_item_alias.js'), ('POS Invoice', 'public/js/vibe_item_alias.js'), ('Purchase Order', 'public/js/vibe_item_alias.js'), ('Purchase Receipt', 'public/js/vibe_item_alias.js'), ('Purchase Invoice', 'public/js/vibe_item_alias.js'), ('Quotation', 'public/js/vibe_stock_query.js'), ('Sales Order', 'public/js/vibe_stock_query.js'), ('Delivery Note', 'public/js/vibe_stock_query.js'), ('Sales Invoice', 'public/js/vibe_stock_query.js'), ('POS Invoice', 'public/js/vibe_stock_query.js'), ('Purchase Order', 'public/js/vibe_stock_query.js'), ('Purchase Receipt', 'public/js/vibe_stock_query.js'), ('Purchase Invoice', 'public/js/vibe_stock_query.js'), ('Stock Entry', 'public/js/vibe_stock_query.js'), ('Material Request', 'public/js/vibe_stock_query.js'), ('Payment Entry', 'public/js/vibe_stock_query.js'), ('Journal Entry', 'public/js/vibe_stock_query.js')]:
    doctype_js[_dt] = _vp_add(doctype_js.get(_dt), _path)
# --- end of Viberp ready-made parts ---


# --- RG Spare full change: POS closing, sales entry screen, enter key ---
doc_events = {k: dict(v) for k, v in (doc_events or {}).items()}
for _dt, _ev, _fn in [
    ("POS Closing Entry", "validate", "sarkarneel531_erp.vibe_parts.pos_closing.validate"),
    ("POS Closing Entry", "on_submit", "sarkarneel531_erp.vibe_parts.pos_closing.on_submit"),
]:
    doc_events.setdefault(_dt, {})[_ev] = _vp_add(doc_events.get(_dt, {}).get(_ev), _fn)
doctype_js = dict(doctype_js or {})
# vibe_keys2.js and vibe_item_names.js load once, through app_include_js below
for _dt, _path in [("Sales Invoice", "public/js/vibe_sales_entry.js"), ("Sales Invoice", "public/js/vibe_credit_store.js")]:
    doctype_js[_dt] = _vp_add(doctype_js.get(_dt), _path)

# --- The alias side panel is gone (owner's request): its script no longer loads on any form.
# "Billed as" and the counter's names now come from vibe_item_names.js; aliases are found in the item dropdown. ---
for _dt in list(doctype_js):
    doctype_js[_dt] = [p for p in _vp_list(doctype_js[_dt]) if p != "public/js/vibe_item_alias.js"]

# --- Stock Query, no tax on screens ---
try:
    app_include_js
except NameError:
    app_include_js = []
try:
    app_include_css
except NameError:
    app_include_css = []
app_include_js = _vp_add(
    app_include_js,
    "/assets/sarkarneel531_erp/js/vibe_item_names.js",
    "/assets/sarkarneel531_erp/js/vibe_stock_query.js",
    "/assets/sarkarneel531_erp/js/vibe_keys2.js",
    "/assets/sarkarneel531_erp/js/vibe_item_all.js",
    "/assets/sarkarneel531_erp/js/vibe_no_tax.js",
    "/assets/sarkarneel531_erp/js/vibe_name_once.js",
    "/assets/sarkarneel531_erp/js/vibe_item_list_once.js",
)
app_include_css = _vp_add(app_include_css, "/assets/sarkarneel531_erp/css/vibe_no_tax.css")
try:
    permission_query_conditions
except NameError:
    permission_query_conditions = {}
try:
    has_permission
except NameError:
    has_permission = {}
permission_query_conditions = dict(permission_query_conditions or {})
permission_query_conditions["Item Price"] = "sarkarneel531_erp.vibe_parts.cost_guard.item_price_conditions"
has_permission = dict(has_permission or {})
has_permission["Item Price"] = "sarkarneel531_erp.vibe_parts.cost_guard.item_price_has_permission"
for _dt, _ev, _fn in [
    ("User", "validate", "sarkarneel531_erp.vibe_parts.cost_guard.apply_role_profile"),
    ("Sales Invoice", "before_validate", "sarkarneel531_erp.vibe_parts.item_alias.carry_billed_as"),
    ("POS Invoice", "before_validate", "sarkarneel531_erp.vibe_parts.item_alias.pos_billed_as_from_map"),
    ("Sales Invoice", "before_validate", "sarkarneel531_erp.vibe_parts.item_alias.pos_billed_as_from_map"),
    ("Sales Invoice", "before_save", "sarkarneel531_erp.vibe_parts.item_alias.pos_billed_as_from_map"),
    ("POS Invoice", "before_save", "sarkarneel531_erp.vibe_parts.item_alias.pos_billed_as_from_map"),
    ("Item", "before_validate", "sarkarneel531_erp.vibe_parts.name_once.fill_item_name"),
    ("Item", "before_insert", "sarkarneel531_erp.vibe_parts.name_once.fill_item_name"),
]:
    doc_events.setdefault(_dt, {})[_ev] = _vp_add(doc_events.get(_dt, {}).get(_ev), _fn)

# --- Store-wise profit: cost centre follows the store warehouse on every line ---
for _dt in ["Sales Invoice", "POS Invoice", "Delivery Note", "Purchase Invoice", "Purchase Receipt"]:
    doc_events.setdefault(_dt, {})["before_validate"] = _vp_add(
        doc_events.get(_dt, {}).get("before_validate"),
        "sarkarneel531_erp.vibe_parts.store_cost_centre.set_store_cost_centre",
    )

# --- Credit sale: stock leaves the user's store, profit counts there (sets the store, then its cost centre) ---
doc_events["Sales Invoice"]["before_validate"] = _vp_add(
    doc_events["Sales Invoice"]["before_validate"],
    "sarkarneel531_erp.vibe_parts.credit_sale_store.apply",
)

# --- Billed as is never empty: lines without a name get the item's own name (after the counter's names are set) ---
for _dt in ["Quotation", "Sales Order", "Delivery Note", "Sales Invoice", "POS Invoice",
            "Purchase Order", "Purchase Receipt", "Purchase Invoice"]:
    doc_events.setdefault(_dt, {})["validate"] = _vp_add(
        doc_events.get(_dt, {}).get("validate"),
        "sarkarneel531_erp.vibe_parts.billed_as_default.fill",
    )

# --- Upload items / Delete items buttons, and the small Add Item pop-up, on the item list ---
try:
    doctype_list_js
except NameError:
    doctype_list_js = {}
doctype_list_js = dict(doctype_list_js or {})
doctype_list_js["Item"] = _vp_add(
    doctype_list_js.get("Item"),
    "public/js/vibe_item_upload_list.js",
    "public/js/vibe_item_delete_list.js",
    "public/js/vibe_item_add_list.js",
)

# --- Main group on Item: filled from the item group tree; follows a group that is moved ---
doc_events.setdefault("Item", {})["validate"] = _vp_add(
    doc_events.get("Item", {}).get("validate"),
    "sarkarneel531_erp.vibe_parts.main_group.fill",
)
doc_events.setdefault("Item Group", {})["on_update"] = _vp_add(
    doc_events.get("Item Group", {}).get("on_update"),
    "sarkarneel531_erp.vibe_parts.main_group.on_group_update",
)
# the item form shows it beside Item Group and fills it as soon as the group is picked
doctype_js["Item"] = _vp_add(doctype_js.get("Item"), "public/js/vibe_main_group.js")

# --- ERPNext's own new-item pop-up (opened from item boxes on bills): unit box hidden, Main group locked and filled ---
app_include_js = _vp_add(app_include_js, "/assets/sarkarneel531_erp/js/vibe_item_quick_entry.js")

# --- Item box on bills and orders: spaces, dashes, other special characters, capitals don't matter; aliases find items ---
app_include_js = _vp_add(app_include_js, "/assets/sarkarneel531_erp/js/vibe_item_search.js")
