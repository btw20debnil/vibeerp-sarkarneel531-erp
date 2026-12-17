// RG Spare: a list of bills opens on the login's own company (RG Spare on RG Spare, RG Shop-1 on RG Shop-1, RG Panel on
// RG Panel). A login that may see several companies (RG Spare) can change the Company filter to see another store.
// Applied once per browser session per list, so clearing the filter by hand is respected. Viberp.
(() => {
	const DOCTYPES = ["Purchase Invoice", "Sales Invoice", "Purchase Order", "Sales Order", "Journal Entry", "Payment Entry",
		"Stock Entry", "Delivery Note", "Purchase Receipt"];
	DOCTYPES.forEach((dt) => {
		const settings = (frappe.listview_settings[dt] = frappe.listview_settings[dt] || {});
		const before = settings.onload;
		settings.onload = function (listview) {
			if (typeof before === "function") before.call(this, listview);
			const key = `vibe_default_company_${dt}`;
			if (sessionStorage.getItem(key)) return;
			sessionStorage.setItem(key, "1");
			frappe.call({
				method: "sarkarneel531_erp.vibe_parts.company_stores.my_companies",
				type: "GET",
				callback(r) {
					const m = r.message || {};
					if (!m.company || (m.count || 0) < 2) return;
					if (listview.filter_area.filter_list.get_filter("company")) return;
					listview.filter_area.add([[dt, "company", "=", m.company]]);
				},
			});
		};
	});
})();
