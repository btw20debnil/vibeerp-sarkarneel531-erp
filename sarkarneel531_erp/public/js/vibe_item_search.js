// RG Spare: the Item box on bills and orders ignores spaces, dashes and other special characters, and capitals.
// ERPNext sets its own item search (with its filters) on these forms; here only the search method is swapped for
// the app's one, which runs ERPNext's search first and adds the items that match once special characters are left out.
(function () {
	const OURS = "sarkarneel531_erp.vibe_parts.item_search.item_query";
	const STANDARD = "erpnext.controllers.queries.item_query";
	const FORMS = ["Quotation", "Sales Order", "Delivery Note", "Sales Invoice", "POS Invoice",
		"Purchase Order", "Purchase Receipt", "Purchase Invoice", "Supplier Quotation",
		"Material Request", "Stock Entry", "Stock Reconciliation"];

	function wrap(frm) {
		const table = frm.fields_dict.items;
		if (!table || !table.grid) return;
		const df = table.grid.get_field("item_code");
		if (!df || (df.get_query && df.get_query.__vibe)) return;
		const before = df.get_query;
		const ours = function () {
			let r = before ? before.apply(this, arguments) : null;
			r = Object.assign({}, r || {});
			if (!r.query || r.query === STANDARD) r.query = OURS;
			return r;
		};
		ours.__vibe = true;
		df.get_query = ours;
	}

	const events = {
		onload_post_render: wrap,
		refresh: wrap,
		// ERPNext sets the item search again when some fields change: wrap it again
		items_add: wrap,
		customer: (frm) => setTimeout(() => wrap(frm), 300),
		supplier: (frm) => setTimeout(() => wrap(frm), 300),
		is_return: (frm) => setTimeout(() => wrap(frm), 300),
		purpose: (frm) => setTimeout(() => wrap(frm), 300),
	};
	FORMS.forEach((dt) => frappe.ui.form.on(dt, events));
})();
