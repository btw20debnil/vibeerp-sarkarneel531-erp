"""Delete items (RG Spare): removes every item matching the Item list's filters, with its Item Prices, in the background.

- The list must be filtered (an unfiltered list is refused) and the person types the number of items to confirm.
- Items already used in a bill, stock entry or other record are kept and listed (ERPNext's own link check decides).
- Only people allowed to delete items can start it. Viberp."""
import json

import frappe
from frappe import _

EVENT = "vibe_item_delete"
EVERY = 100
SHOW = 25


def _names(filters):
    if isinstance(filters, str):
        filters = json.loads(filters or "[]")
    if not filters:
        frappe.throw(_("Filter the item list first, so only the items you mean are deleted."))
    return frappe.get_all("Item", filters=filters, pluck="name", limit=0)


@frappe.whitelist(methods=["GET"])
def count(filters: str):
    frappe.has_permission("Item", "delete", throw=True)
    return len(_names(filters))


@frappe.whitelist(methods=["POST"])
def start(filters: str, confirm_count: int):
    frappe.has_permission("Item", "delete", throw=True)
    names = _names(filters)
    if int(confirm_count) != len(names):
        frappe.throw(_("The list shows {0} items. Type exactly that number to confirm.").format(len(names)))
    if not names:
        frappe.throw(_("No items match the filters."))
    # standard queue: it always has a worker (the long queue may not)
    frappe.enqueue(
        "sarkarneel531_erp.vibe_parts.item_delete.run",
        queue="default",
        timeout=14400,
        names=names,
        user=frappe.session.user,
    )
    return {"items": len(names)}


def run(names, user):
    frappe.set_user(user)
    out = {"stage": "done", "total": len(names), "deleted": 0, "prices_deleted": 0, "kept": []}
    frappe.publish_realtime(EVENT, {"stage": "progress", "progress": 0, "total": len(names)}, user=user)
    try:
        for n, name in enumerate(names, 1):
            try:
                prices = frappe.db.count("Item Price", {"item_code": name})
                frappe.db.delete("Item Price", {"item_code": name})
                frappe.delete_doc("Item", name, force=False, ignore_permissions=False)
                out["deleted"] += 1
                out["prices_deleted"] += prices
            except Exception as e:
                frappe.db.rollback()
                out["kept"].append(f"{name}: {str(e)[:120]}")
            if n % EVERY == 0:
                frappe.db.commit()
                frappe.publish_realtime(EVENT, {"stage": "progress", "progress": n, "total": len(names)}, user=user)
        frappe.db.commit()
        out["kept_count"] = len(out["kept"])
        out["kept"] = out["kept"][:SHOW]
        frappe.publish_realtime(EVENT, out, user=user)
    except Exception:
        frappe.log_error(title="Delete items failed")
        frappe.publish_realtime(EVENT, {"stage": "failed"}, user=user)
        raise
