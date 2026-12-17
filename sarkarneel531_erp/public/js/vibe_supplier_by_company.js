// Purchase bills: the Supplier box offers the suppliers of the bill's company (its store, and stores sharing suppliers
// with it). Store A therefore sees only its own suppliers here; to buy from another store's supplier, change the Company.
(() => {
	const cache = {};
	const stores_of = async (company) => {
		if (!company) return [];
		if (!(company in cache))
			cache[company] = (await frappe.call({ method: "sarkarneel531_erp.vibe_parts.store_sharing.suppliers_of_company",
				type: "GET", args: { company } })).message || [];
		return cache[company];
	};
	// ERPNext sets its own supplier query while the form is set up, so ours is set afterwards (and again when the company changes)
	const apply = async (frm) => {
		const stores = await stores_of(frm.doc.company);
		frm.set_query("supplier", (doc) => {
			const q = erpnext.queries.supplier ? erpnext.queries.supplier(doc) : {};
			const filters = Object.assign({}, q.filters || {});
			if (stores.length) filters.custom_supplier_store = ["in", stores];
			return Object.assign({}, q, { filters });
		});
	};
	for (const dt of ["Purchase Invoice", "Purchase Order", "Purchase Receipt", "Supplier Quotation", "Request for Quotation"]) {
		frappe.ui.form.on(dt, {
			refresh: apply,
			company: apply,
		});
	}
})();
