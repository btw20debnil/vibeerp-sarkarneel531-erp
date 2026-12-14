// Sales Invoice list: a store-to-store sale shows "In transit" until the other store accepts it, then "Received".
(() => {
	const settings = (frappe.listview_settings["Sales Invoice"] = frappe.listview_settings["Sales Invoice"] || {});
	settings.add_fields = [...new Set([...(settings.add_fields || []), "custom_transfer_status"])];
	const before = settings.get_indicator;
	settings.get_indicator = function (doc) {
		if (doc.docstatus === 1 && doc.custom_transfer_status === "In transit") return [__("In transit"), "orange", "custom_transfer_status,=,In transit"];
		if (doc.docstatus === 1 && doc.custom_transfer_status === "Received") return [__("Received"), "green", "custom_transfer_status,=,Received"];
		return typeof before === "function" ? before.call(this, doc) : undefined;
	};
})();
