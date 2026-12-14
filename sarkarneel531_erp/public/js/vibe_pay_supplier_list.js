// Purchase Invoice list: a "Pay Supplier" button that opens the small Supplier Payment form (supplier name + amount).
// If the list is filtered to one supplier, that supplier is filled in. Viberp.
(() => {
	const settings = (frappe.listview_settings["Purchase Invoice"] = frappe.listview_settings["Purchase Invoice"] || {});
	const before = settings.onload;
	settings.onload = function (listview) {
		if (typeof before === "function") before.call(this, listview);
		if (!frappe.model.can_create("Supplier Payment")) return;
		listview.page.add_inner_button(__("Pay Supplier"), () => {
			const hit = (listview.get_filters_for_args() || []).find((f) => f[1] === "supplier" && f[2] === "=" && f[3]);
			frappe.new_doc("Supplier Payment", hit ? { supplier: hit[3] } : {});
		});
	};
})();
