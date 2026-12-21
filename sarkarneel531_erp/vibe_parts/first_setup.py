"""First setup of a new RG Spare site. It runs by itself when the app is installed on an empty site (Frappe Cloud or any
bench), so the site is ready to use: the setup wizard answers, the three companies with their store warehouse and cost
centre, the item groups, the shop-buys-from-head records, the counter profile, the store settings and the three store logins.

- auto() is what install and migrate call. It works once per site, and never on a site that has other companies in it.
  If something goes wrong the install still finishes; the error is in the Error Log and the next migrate tries again.
- By hand:  bench --site <site> execute sarkarneel531_erp.vibe_parts.first_setup.run
Safe to run again: it only adds what is missing."""
import frappe
from frappe.utils import getdate, today

MARKER = "vibe_first_setup_done"
STARTED = "vibe_first_setup_started"
HEAD = "RG Spare"
SHOP = "RG Shop-1"
COMPANIES = [(HEAD, "RGS"), ("RG Panel", "RGP"), (SHOP, "RGSH")]
ITEM_GROUPS = [HEAD, "RG Panel"]
# made by ERPNext for every company; here each company has one warehouse, its store
UNUSED_WAREHOUSES = ["Stores", "Work In Progress", "Finished Goods", "Goods In Transit"]


def auto():
    if frappe.db.get_default(MARKER):
        return
    ours = {name for name, _abbr in COMPANIES}
    have = set(frappe.get_all("Company", pluck="name"))
    if have - ours:
        return  # someone else's books: never touched
    if have == ours and not frappe.db.get_default(STARTED):
        done()  # already set up by hand
        return
    installing, frappe.flags.in_install = frappe.flags.in_install, False  # ERPNext skips parts of its own setup during an install
    try:
        run()
    except Exception:
        frappe.db.rollback()
        frappe.log_error(title="RG Spare first setup failed")
        frappe.db.commit()
        print("RG Spare first setup did not finish. It is tried again on the next migrate. The reason:")
        print(frappe.get_traceback())
    finally:
        frappe.flags.in_install = installing


def run():
    frappe.db.set_default(STARTED, "1")  # kept even if a later step fails, so the next migrate carries on from there
    frappe.db.commit()
    wizard()
    for name, abbr in COMPANIES:
        company(name, abbr)
        store(name, abbr)
    frappe.db.set_single_value("Global Defaults", "default_company", HEAD)
    item_groups()
    settings_again()
    shop_buys_from_head()
    from sarkarneel531_erp.vibe_parts import make_store_logins

    make_store_logins.run()
    counter()
    # the app's own save rules do not run during its install: the new logins get their menus (RG Store) here
    from sarkarneel531_erp.vibe_parts import store_menus

    store_menus.setup()
    done()


def settings_again():
    """Every setting the app makes on a migrate, once more: during the install some of them ran before the boxes they
    change, or the companies they need, were there. Twice, as a setting may depend on one that comes later in the list."""
    from sarkarneel531_erp.vibe_parts import store_settings

    me = f"{auto.__module__}.{auto.__name__}"
    for _round in range(2):
        for path in frappe.get_hooks("after_migrate", app_name="sarkarneel531_erp"):
            if path != me:
                frappe.get_attr(path)()
        frappe.clear_cache()
    store_settings.apply_site_settings()  # these run once per site, so they are done when every box is there
    if frappe.db.exists("UOM", "Pcs"):
        frappe.db.set_single_value("Stock Settings", "stock_uom", "Pcs")


def done():
    frappe.db.set_default(MARKER, "1")
    frappe.db.commit()


def wizard():
    if frappe.is_setup_complete():
        return
    from frappe.desk.page.setup_wizard.setup_wizard import setup_complete

    now = getdate(today())
    year = now.year if now.month >= 4 else now.year - 1  # April to March
    name, abbr = COMPANIES[0]
    setup_complete({
        "language": "English", "country": "India", "timezone": "Asia/Kolkata", "currency": "INR",
        "company_name": name, "company_abbr": abbr, "domains": ["Distribution"],
        "fy_start_date": f"{year}-04-01", "fy_end_date": f"{year + 1}-03-31",
        "chart_of_accounts": "India - Chart of Accounts", "enable_telemetry": 0,
    })
    if not frappe.is_setup_complete():
        frappe.throw("The setup wizard did not finish.")


def company(name, abbr):
    if not frappe.db.exists("Company", name):
        frappe.get_doc({"doctype": "Company", "company_name": name, "abbr": abbr, "default_currency": "INR", "country": "India",
                        "chart_of_accounts": "India - Chart of Accounts",
                        "create_chart_of_accounts_based_on": "Standard Template"}).insert(ignore_permissions=True)
    if frappe.get_meta("Company").has_field("custom_store_name") and not frappe.db.get_value("Company", name, "custom_store_name"):
        frappe.db.set_value("Company", name, "custom_store_name", name)


def store(name, abbr):
    """The store's own warehouse and cost centre, named "<store> - <abbr>"."""
    own = f"{name} - {abbr}"
    if not frappe.db.exists("Warehouse", own):
        frappe.get_doc({"doctype": "Warehouse", "warehouse_name": name, "company": name,
                        "parent_warehouse": f"All Warehouses - {abbr}"}).insert(ignore_permissions=True)
    root = frappe.db.get_value("Cost Center", {"company": name, "is_group": 1, "parent_cost_center": ["in", ["", None]]}, "name")
    if root == own:  # ERPNext names the company's top cost centre like the store: that one becomes the group
        root = frappe.rename_doc("Cost Center", own, f"{name} Group - {abbr}", force=True)
        frappe.db.set_value("Cost Center", root, "cost_center_name", f"{name} Group")
    if not frappe.db.exists("Cost Center", own):
        # ERPNext keeps a company's own name for its top cost centre, so this one is made as "... Store" and then renamed
        made = frappe.get_doc({"doctype": "Cost Center", "cost_center_name": f"{name} Store", "company": name,
                               "parent_cost_center": root, "is_group": 0}).insert(ignore_permissions=True)
        frappe.rename_doc("Cost Center", made.name, own, force=True)
        frappe.db.set_value("Cost Center", own, "cost_center_name", f"{name} Store")
    if not frappe.db.get_value("Company", name, "default_warehouse"):
        frappe.db.set_value("Company", name, "default_warehouse", own)
    remove_unused_warehouses(name, abbr, own)


def remove_unused_warehouses(company, abbr, own):
    if frappe.db.exists("Stock Ledger Entry", {"company": company}):
        return
    unused = [w for w in (f"{n} - {abbr}" for n in UNUSED_WAREHOUSES) if frappe.db.exists("Warehouse", w)]
    for f in frappe.get_meta("Company").get("fields", {"fieldtype": "Link", "options": "Warehouse"}):
        if frappe.db.get_value("Company", company, f.fieldname) in unused:
            frappe.db.set_value("Company", company, f.fieldname, own if f.fieldname == "default_warehouse" else None)
    for single in ("Stock Settings", "Manufacturing Settings"):
        for f in frappe.get_meta(single).get("fields", {"fieldtype": "Link", "options": "Warehouse"}):
            if frappe.db.get_single_value(single, f.fieldname) in unused:
                frappe.db.set_single_value(single, f.fieldname, None)
    for w in unused:
        frappe.delete_doc("Warehouse", w, ignore_permissions=True, force=True)


def item_groups():
    """Each store's items live under a top group named like the store."""
    for g in ITEM_GROUPS:
        if not frappe.db.exists("Item Group", g):
            frappe.get_doc({"doctype": "Item Group", "item_group_name": g, "parent_item_group": "All Item Groups", "is_group": 1}
                           ).insert(ignore_permissions=True)


def shop_buys_from_head():
    """RG Shop-1 buys only from RG Spare: it is RG Spare's customer, and RG Spare is its supplier."""
    if not frappe.db.exists("Customer", SHOP):
        group = f"{SHOP} Customers"
        if not frappe.db.exists("Customer Group", group):
            frappe.get_doc({"doctype": "Customer Group", "customer_group_name": group,
                            "parent_customer_group": "All Customer Groups"}).insert(ignore_permissions=True)
        _party("Customer", {"customer_name": SHOP, "customer_group": group, "territory": "All Territories"}, HEAD, "custom_customer_store")
    if not frappe.db.exists("Supplier", HEAD):
        _party("Supplier", {"supplier_name": HEAD, "country": "India"}, SHOP, "custom_supplier_store")


def _party(doctype, values, store_mark, field):
    doc = frappe.get_doc({"doctype": doctype, f"{doctype.lower()}_type": "Company", **values})
    if doc.meta.has_field(field):
        doc.set(field, store_mark)
    doc.insert(ignore_permissions=True)
    if doc.meta.has_field(field) and doc.get(field) != store_mark:
        doc.db_set(field, store_mark)


def counter():
    """RG Spare's counter (POS) for the Store A login."""
    name, abbr = f"{HEAD} POS", COMPANIES[0][1]
    own, user = f"{HEAD} - {abbr}", "storea.test@example.com"
    if frappe.db.exists("POS Profile", name):
        return
    frappe.get_doc({
        "doctype": "POS Profile", "__newname": name, "name": name, "company": HEAD, "country": "India", "currency": "INR",
        "warehouse": own, "cost_center": own, "selling_price_list": "Standard Selling", "update_stock": 1,
        "write_off_account": f"Write Off - {abbr}", "write_off_cost_center": own, "write_off_limit": 1,
        "print_format": "Receipt 80mm" if frappe.db.exists("Print Format", "Receipt 80mm") else None,
        "payments": [{"mode_of_payment": "Cash", "default": 1}],
        "applicable_for_users": [{"user": user, "default": 1}] if frappe.db.exists("User", user) else [],
    }).insert(ignore_permissions=True)
