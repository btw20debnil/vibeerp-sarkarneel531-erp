// Sales Invoice list: a "Receive Payment" button that opens the small Customer Payment form (customer name + amount).
// If the list is filtered to one customer, that customer is filled in. Viberp.
(() => {
	const settings = (frappe.listview_settings["Sales Invoice"] = frappe.listview_settings["Sales Invoice"] || {});
	const before = settings.onload;
	settings.onload = function (listview) {
		if (typeof before === "function") before.call(this, listview);
		if (!frappe.model.can_create("Customer Payment")) return;
		listview.page.add_inner_button(__("Receive Payment"), () => {
			const hit = (listview.get_filters_for_args() || []).find((f) => f[1] === "customer" && f[2] === "=" && f[3]);
			frappe.new_doc("Customer Payment", hit ? { customer: hit[3] } : {});
		});
	};
})();
