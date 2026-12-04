"""ONE-OFF practice helper. Not called from hooks, setup or install, so these logins never reach a live site.
Run in the sandbox:  bench --site <site> execute sarkarneel531_erp.vibe_parts.sample_logins.create_sample_logins
No warehouse User Permissions are added: nothing restricts a cashier to one store; the POS Profile picks the store."""

import frappe

PASSWORD = "Practice@123"
LOGINS = [
    ("owner.test@rgspare.test", "Owner Test", "Owner / General Manager"),
    ("executive.test@rgspare.test", "Executive Test", "Sales and Purchase Executive"),
    ("cashier1.test@rgspare.test", "Cashier One", "Cashier"),
    ("cashier2.test@rgspare.test", "Cashier Two", "Cashier"),
]


def create_sample_logins():
    from sarkarneel531_erp.setup.setup_data import ROLE_PROFILES

    out = []
    for email, first, profile in LOGINS:
        if frappe.db.exists("User", email):
            user = frappe.get_doc("User", email)
        else:
            user = frappe.new_doc("User")
            user.email = email
            user.first_name = first
            user.send_welcome_email = 0
            user.user_type = "System User"
        user.enabled = 1
        user.role_profile_name = profile
        have = {r.role for r in user.get("roles") or []}
        for role in ROLE_PROFILES.get(profile, []):
            if role not in have and frappe.db.exists("Role", role):
                user.append("roles", {"role": role})
        user.new_password = PASSWORD
        user.flags.ignore_permissions = True
        user.save()
        out.append(email)
    frappe.db.commit()
    return out
