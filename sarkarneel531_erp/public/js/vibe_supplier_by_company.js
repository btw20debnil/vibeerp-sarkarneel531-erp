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
	for (const dt of ["Purchase Invoice", "Purchase Order", "Purchase Receipt", "Supplier Quotation", "Request for Quotation"]) {
		frappe.ui.form.on(dt, {
			async setup(frm) {
				frm.set_query("supplier", () => {
					const s = frm.vibe_supplier_stores || [];
					return s.length ? { filters: { custom_supplier_store: ["in", s] } } : {};
				});
				frm.vibe_supplier_stores = await stores_of(frm.doc.company);
			},
			async company(frm) {
				frm.vibe_supplier_stores = await stores_of(frm.doc.company);
			},
			async onload_post_render(frm) {
				frm.vibe_supplier_stores = await stores_of(frm.doc.company);
			},
		});
	}
})();
