"""The three store logins: storea / storeb / storec .test@example.com, each a Store Admin limited to its own store.
Made by first_setup.py on a new site; a login that is already there is left as it is.

Passwords are never kept in this code (the repository can be read by others). They come from, in this order:
- the password given here:  bench --site <site> execute sarkarneel531_erp.vibe_parts.make_store_logins.run --kwargs "{'password': '...'}"
  (this also changes the password of logins that already exist)
- the site config key  store_login_password  (on Frappe Cloud: the site's Config), read when the logins are made
- neither: the logins are made without a password. Administrator opens the user and fills in New Password."""
import frappe

# login, store company, top item group it may see, extra roles
LOGINS = [
    ("storea.test@example.com", "Store A", "RG Spare", "RG Spare", ["Item Manager"]),
    ("storeb.test@example.com", "Store B", "RG Shop-1", "RG Spare", []),
    ("storec.test@example.com", "Store C", "RG Panel", "RG Panel", ["Item Manager"]),
]
ROLES = ["Accounts User", "Purchase Manager", "Purchase Master Manager", "Purchase User", "Sales Master Manager", "Sales User",
         "Stock User", "Store Admin"]


def run(password=None):
    from frappe.utils.password import update_password

    for email, name, company, group, extra in LOGINS:
        if not frappe.db.exists("Company", company):
            print(f"skipped {email}: there is no company {company}")
            continue
        new = not frappe.db.exists("User", email)
        if new:
            user = frappe.get_doc({"doctype": "User", "email": email, "first_name": name, "send_welcome_email": 0,
                                   "user_type": "System User", "language": "en", "time_zone": "Asia/Kolkata"})
            for role in ROLES + extra:
                if frappe.db.exists("Role", role):
                    user.append("roles", {"role": role})
            if frappe.db.exists("Module Profile", "RG Store"):
                user.module_profile = "RG Store"  # the store menus (store_menus.py)
            user.flags.no_welcome_mail = True
            user.insert(ignore_permissions=True)
            for allow, value, default in (("Company", company, 1), ("Item Group", group, 0)):
                if frappe.db.exists(allow, value) and not frappe.db.exists("User Permission", {"user": email, "allow": allow, "for_value": value}):
                    frappe.get_doc({"doctype": "User Permission", "user": email, "allow": allow, "for_value": value,
                                    "is_default": default, "apply_to_all_doctypes": 1}).insert(ignore_permissions=True)
        pw = password or (new and frappe.conf.get("store_login_password"))
        if pw:
            update_password(email, pw)
        print(f"{email}: {'made' if new else 'already there'}, {company}{', password set' if pw else ''}")
    frappe.db.commit()
