"""First setup of a new RG Spare site: the setup wizard answers and the three companies, each with its store warehouse and
cost centre (a warehouse and a cost centre named like the store, e.g. "RG Panel - RGP"), as the stores expect.
Run once on a new site:  bench --site <site> execute sarkarneel531_erp.vibe_parts.first_setup.run
Safe to run again (it only adds what is missing)."""
import frappe

COMPANIES = [("RG Spare", "RGS"), ("RG Panel", "RGP"), ("RG Shop-1", "RGSH")]


def run():
    wizard()
    for name, abbr in COMPANIES:
        company(name, abbr)
        store(name, abbr)
    frappe.db.set_single_value("Global Defaults", "default_company", COMPANIES[0][0])
    frappe.db.commit()
    # the store settings (Head / Branch roles, sharing) need the companies, so run them now that they exist
    from sarkarneel531_erp.vibe_parts import store_settings

    store_settings.setup()
    frappe.db.commit()


def wizard():
    from frappe.utils import cint

    if cint(frappe.db.get_single_value("System Settings", "setup_complete")):
        return
    from frappe.desk.page.setup_wizard.setup_wizard import setup_complete

    name, abbr = COMPANIES[0]
    setup_complete({
        "language": "English", "country": "India", "timezone": "Asia/Kolkata", "currency": "INR",
        "company_name": name, "company_abbr": abbr, "domains": ["Distribution"],
        "fy_start_date": "2026-04-01", "fy_end_date": "2027-03-31",
        "full_name": "Administrator", "email": "admin@rgspare.example",
        "chart_of_accounts": "India - Chart of Accounts", "bank_account": "Bank",
        "company_tagline": "", "enable_telemetry": 0,
    })
    frappe.db.commit()


def company(name, abbr):
    if frappe.db.exists("Company", name):
        return
    frappe.get_doc({"doctype": "Company", "company_name": name, "abbr": abbr, "default_currency": "INR", "country": "India",
                    "chart_of_accounts": "India - Chart of Accounts", "create_chart_of_accounts_based_on": "Standard Template"}
                   ).insert(ignore_permissions=True)


def store(name, abbr):
    """The store's own warehouse and cost centre, named "<store> - <abbr>"."""
    wh = f"{name} - {abbr}"
    if not frappe.db.exists("Warehouse", wh):
        frappe.get_doc({"doctype": "Warehouse", "warehouse_name": name, "company": name,
                        "parent_warehouse": f"All Warehouses - {abbr}"}).insert(ignore_permissions=True)
    if not frappe.db.exists("Cost Center", wh):
        root = frappe.db.get_value("Cost Center", {"company": name, "is_group": 1, "parent_cost_center": ["in", ["", None]]}, "name")
        if root == wh:  # the company's top cost centre has the store's name: give it a "Group" name first
            root = frappe.rename_doc("Cost Center", root, f"{name} Group - {abbr}", force=True)
        frappe.get_doc({"doctype": "Cost Center", "cost_center_name": name, "company": name, "parent_cost_center": root,
                        "is_group": 0}).insert(ignore_permissions=True)
    frappe.db.set_value("Company", name, "default_warehouse", wh) if frappe.get_meta("Company").has_field("default_warehouse") else None
