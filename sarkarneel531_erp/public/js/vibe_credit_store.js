// Credit sale (Viberp): a new Sales Invoice that is not a counter bill takes stock out of a store, so stock shown on
// the lines and the store-wise profit are right. Update Stock is switched on (which shows Source Warehouse) and the
// user's own store is filled in when they have one. The server checks the same on save.
frappe.ui.form.on("Sales Invoice", {
	onload_post_render(frm) {
		const d = frm.doc;
		if (!frm.is_new() || d.is_pos || d.is_return) return;
		if ((d.items || []).some((r) => r.delivery_note)) return;
		if (!d.update_stock) frm.set_value("update_stock", 1);
		if (d.set_warehouse || !d.company) return;
		frappe.call({
			method: "sarkarneel531_erp.vibe_parts.credit_sale_store.my_store",
			args: { company: d.company },
			type: "GET",
			callback: (r) => {
				if (r.message && frm.is_new() && !frm.doc.is_pos && !frm.doc.set_warehouse) {
					frm.set_value("set_warehouse", r.message);
				}
			},
		});
	},
});
