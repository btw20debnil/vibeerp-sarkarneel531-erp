import frappe
from frappe.utils import flt


@frappe.whitelist(methods=["GET", "POST"])
def get_credit_status(customer=None, company=None):
    """Read-only: text describing the customer's credit."""
    if not customer:
        return ""
    frappe.has_permission("Customer", "read", customer, throw=True)
    from sarkarneel531_erp.vibe_parts.company_stores import user_company

    company = company or user_company()
    from erpnext.selling.doctype.customer.customer import get_credit_limit, get_customer_outstanding

    # looks at the customer, then the customer group, then Accounts Settings
    limit = flt(get_credit_limit(customer, company))
    if limit <= 0:
        return "NO CREDIT"
    outstanding = flt(get_customer_outstanding(customer, company))
    return f"Credit limit: {limit:,.2f}, outstanding: {outstanding:,.2f}"
