// RG Spare: picking an item on a Sales Order or Sales Invoice fills in the rate this customer paid last time.
// The rate can still be typed over afterwards. An item the customer never bought keeps the normal selling price.
// ERPNext fills in its own price a moment after the item is picked, so the customer's rate is put in again if it
// lands later, for a few seconds after the pick.
(() => {
	const WINDOW_MS = 4000;
	const state = {}; // by row name

	const apply = (cdt, cdn) => {
		const s = state[cdn];
		const row = locals[cdt] && locals[cdt][cdn];
		if (!s || !row || row.item_code !== s.item || Date.now() > s.until || !flt(s.rate)) return;
		if (window.vibe_typed && window.vibe_typed(cdn, "rate") !== undefined) return; // the person typed a rate: that one stays
		if (flt(row.price_list_rate) !== flt(s.rate)) {
			frappe.model.set_value(cdt, cdn, "price_list_rate", s.rate);
		} else if (flt(row.rate) !== flt(s.rate)) {
			frappe.model.set_value(cdt, cdn, "rate", s.rate);
		}
	};

	const handlers = (child) => ({
		item_code(frm, cdt, cdn) {
			const row = locals[cdt][cdn];
			delete state[cdn];
			if (!row.item_code || row.is_free_item || frm.doc.is_return || !frm.doc.customer || frm.doc.docstatus !== 0) return;
			const item = row.item_code;
			frappe.call({
				method: "sarkarneel531_erp.vibe_parts.last_rate.last_rate",
				type: "GET",
				args: { customer: frm.doc.customer, item_code: item, uom: row.uom || "" },
				callback(r) {
					const cur = locals[cdt][cdn];
					if (!r.message || !cur || cur.item_code !== item) return;
					state[cdn] = { item, rate: r.message, until: Date.now() + WINDOW_MS };
					apply(cdt, cdn);
					setTimeout(() => apply(cdt, cdn), 1200);
				},
			});
		},
		price_list_rate(frm, cdt, cdn) {
			apply(cdt, cdn);
		},
	});

	frappe.ui.form.on("Sales Order Item", handlers("Sales Order Item"));
	frappe.ui.form.on("Sales Invoice Item", handlers("Sales Invoice Item"));
})();
