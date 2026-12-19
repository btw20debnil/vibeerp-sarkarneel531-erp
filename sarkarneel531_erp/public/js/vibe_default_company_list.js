// RG Spare: a list of bills opens on the login's own company (RG Spare on RG Spare, RG Shop-1 on RG Shop-1, RG Panel on
// RG Panel). A login that may see several companies (RG Spare) can change the Company filter to see another store.
// Applied each time the list is opened with no company filter in it (a filter typed by hand stays while the list is open).
(() => {
	const DOCTYPES = ["Purchase Invoice", "Sales Invoice", "Purchase Order", "Sales Order", "Journal Entry", "Payment Entry",
		"Stock Entry", "Delivery Note", "Purchase Receipt"];
	// The four order and invoice lists open on every document of the store: a Customer or Supplier filter left over from
	// the last visit (Frappe remembers filters) is dropped. One that comes from a link (for example "view invoices" on a
	// customer) has the party in the address, and stays.
	const PARTY_FIELDS = {
		"Sales Invoice": ["customer", "customer_name"], "Sales Order": ["customer", "customer_name"],
		"Purchase Invoice": ["supplier", "supplier_name"], "Purchase Order": ["supplier", "supplier_name"],
	};
	function drop_party_filter(listview, dt) {
		if (PARTY_FIELDS[dt].some((f) => new URLSearchParams(location.search).has(f))) return;
		let tries = 0;
		const tick = () => {
			const list = listview.filter_area && listview.filter_area.filter_list;
			const boxes = listview.page && listview.page.fields_dict;
			if (!list || !list.filters || !boxes) return ++tries < 20 && setTimeout(tick, 150);
			let changed = false;
			PARTY_FIELDS[dt].forEach((f) => {
				if (list.get_filter(f)) { try { listview.filter_area.remove(f); changed = true; } catch (e) { /* already gone */ } }
				// the Customer / Supplier box at the top of the list is a standard filter: empty it too
				const box = boxes[f];
				if (box && box.get_value && box.get_value()) { box.set_value(""); changed = true; }
			});
			if (changed) listview.refresh();
		};
		tick();
	}

	DOCTYPES.forEach((dt) => {
		const settings = (frappe.listview_settings[dt] = frappe.listview_settings[dt] || {});
		const before = settings.onload;
		settings.onload = function (listview) {
			if (typeof before === "function") before.call(this, listview);
			if (PARTY_FIELDS[dt]) drop_party_filter(listview, dt);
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
