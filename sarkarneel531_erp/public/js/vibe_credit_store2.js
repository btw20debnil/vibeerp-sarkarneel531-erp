// Credit sale (Viberp): a new Sales Invoice that is not a counter bill takes stock out of a store, so stock shown on
// the lines and the store-wise profit are right. Update Stock is switched on. A user who belongs to a store gets that
// store set by itself and does not see the Source Warehouse box at all; a user with no store (the owner) still chooses
// it. The server checks the same on save. (New file name: the site caches the old one.)
frappe.ui.form.on("Sales Invoice", {
	onload_post_render(frm) {
		const d = frm.doc;
		if (!frm.is_new() || d.is_pos || d.is_return) return;
		if ((d.items || []).some((r) => r.delivery_note)) return;
		if (!d.update_stock) frm.set_value("update_stock", 1);
		if (!d.company) return;
		frappe.call({
			method: "sarkarneel531_erp.vibe_parts.credit_sale_store.my_store",
			args: { company: d.company },
			type: "GET",
			callback: (r) => {
				if (!r.message || !frm.is_new() || frm.doc.is_pos) return;
				frm._vibe_store = r.message;
				if (frm.doc.set_warehouse !== r.message) frm.set_value("set_warehouse", r.message);
				frm.set_df_property("set_warehouse", "hidden", 1);
			},
		});
	},
	refresh(frm) {
		if (frm._vibe_store && frm.doc.docstatus === 0) frm.set_df_property("set_warehouse", "hidden", 1);
	},
	update_stock(frm) {
		if (frm._vibe_store && frm.doc.docstatus === 0) frm.set_df_property("set_warehouse", "hidden", 1);
	},
});
