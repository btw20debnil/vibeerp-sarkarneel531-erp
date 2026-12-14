// Purchases (Viberp): a user who belongs to a store buys for that store. On a new Purchase Order or Purchase Invoice the
// store is filled in by itself and its box is hidden; the Purchase Invoice also has Update Stock on, so the goods come
// into that store. A user with no store (the owner) sees the box and chooses. The server checks the same on save.
for (const dt of ["Purchase Order", "Purchase Invoice"]) {
	const hide = (frm) => {
		if (frm._vibe_store && frm.doc.docstatus === 0) frm.set_df_property("set_warehouse", "hidden", 1);
	};
	frappe.ui.form.on(dt, {
		onload_post_render(frm) {
			const d = frm.doc;
			if (!frm.is_new() || d.is_return || !d.company) return;
			if ((d.items || []).some((r) => r.purchase_receipt)) return;
			frappe.call({
				method: "sarkarneel531_erp.vibe_parts.purchase_store.my_store",
				args: { company: d.company },
				type: "GET",
				callback: (r) => {
					if (!r.message || !frm.is_new()) return;
					frm._vibe_store = r.message;
					if (dt === "Purchase Invoice" && !frm.doc.update_stock) frm.set_value("update_stock", 1);
					if (frm.doc.set_warehouse !== r.message) frm.set_value("set_warehouse", r.message);
					hide(frm);
				},
			});
		},
		refresh: hide,
		update_stock: hide,
	});
}
