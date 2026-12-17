// General Ledger: a Voucher Type filter (Day Book has one already), so a store can show only its Sales Invoices.
(() => {
	let report = frappe.query_reports["General Ledger"];
	const add = (r) => {
		if (r && r.filters && !r.filters.some((f) => f.fieldname === "voucher_type")) {
			const at = r.filters.findIndex((f) => f.fieldname === "voucher_no");
			r.filters.splice(at < 0 ? r.filters.length : at + 1, 0, {
				fieldname: "voucher_type",
				label: __("Voucher Type"),
				fieldtype: "Select",
				options: "\nSales Invoice\nPurchase Invoice\nPayment Entry\nJournal Entry\nStock Entry\nDelivery Note\nPurchase Receipt\nCustomer Payment\nSupplier Payment",
			});
		}
		return r;
	};
	// ERPNext sets the report when it is opened, so the filter is added at that moment
	Object.defineProperty(frappe.query_reports, "General Ledger", {
		configurable: true,
		enumerable: true,
		get: () => report,
		set: (v) => { report = add(v); },
	});
	add(report);
})();
