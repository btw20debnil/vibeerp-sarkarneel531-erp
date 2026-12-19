"""Make the three store logins: storea / storeb / storec .test@example.com, each limited to its own store.
Run once on a new site:
  bench --site <site> execute sarkarneel531_erp.vibe_parts.make_store_logins.run --kwargs "{'password': 'ChooseOne1!'}"
Without a password one is made up and written to ~/store-logins.txt (only you can read it); nothing is printed.
Safe to run again: it fixes roles and permissions and leaves existing passwords alone unless a password is given."""
import os
import secrets

import frappe

# login, store company, item groups it may see, extra roles
LOGINS = [
    ("storea", "RG Spare", ["RG Spare"], ["Item Manager"]),
    ("storeb", "RG Shop-1", ["RG Spare"], []),
    ("storec", "RG Panel", ["RG Panel"], ["Item Manager"]),
]
ROLES = ["Accounts User", "Purchase Manager", "Purchase Master Manager", "Purchase User", "Sales Master Manager", "Sales User",
         "Stock User", "Store Admin"]


def run(password=None, prefix="store"):
    made = {}
    for key, company, groups, extra in LOGINS:
        if not frappe.db.exists("Company", company):
            print(f"skipped {key}: company {company} does not exist"); continue
        email = f"{prefix}{key[5:]}.test@example.com"
        pw = password or secrets.token_urlsafe(9) + "#1"
        new = not frappe.db.exists("User", email)
        u = frappe.get_doc("User", email) if not new else frappe.new_doc("User")
        if new:
            u.update({"email": email, "first_name": f"Store {key[-1].upper()}", "send_welcome_email": 0, "user_type": "System User"})
        wanted = [r for r in ROLES + extra if frappe.db.exists("Role", r)]
        u.set("roles", [r for r in u.roles if r.role != "System Manager"])
        for r in wanted:
            if not any(x.role == r for x in u.roles):
                u.append("roles", {"role": r})
        u.save(ignore_permissions=True)
        if new or password:
            from frappe.utils.password import update_password
            update_password(email, pw); made[email] = pw
        for p in frappe.get_all("User Permission", filters={"user": email}, pluck="name"):
            frappe.delete_doc("User Permission", p, force=1, ignore_permissions=True)
        want = [("Company", company, 1)] + [("Item Group", g, 0) for g in groups if frappe.db.exists("Item Group", g)]
        for allow, val, df in want:
            frappe.get_doc({"doctype": "User Permission", "user": email, "allow": allow, "for_value": val, "is_default": df,
                            "apply_to_all_doctypes": 1}).insert(ignore_permissions=True)
        print("ready:", email, "->", company)
    frappe.db.commit()
    if made and not password:
        path = os.path.expanduser("~/store-logins.txt")
        with open(path, "w") as f:
            f.write("".join(f"{e}  {p}\n" for e, p in made.items()))
        os.chmod(path, 0o600)
        print("passwords written to", path)
