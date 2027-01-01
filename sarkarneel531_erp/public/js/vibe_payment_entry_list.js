// Payment Entry list: no ID column (the Voucher No and title say which entry it is). Column order: tally_voucher.setup.
frappe.listview_settings["Payment Entry"] = frappe.listview_settings["Payment Entry"] || {};
frappe.listview_settings["Payment Entry"].hide_name_column = true;
// Store Transaction column: orange while the money is on its way, green once the other store received it
frappe.listview_settings["Payment Entry"].formatters = Object.assign(frappe.listview_settings["Payment Entry"].formatters || {}, {
	custom_store_txn_status(value) {
		if (!value) return "";
		const color = value === "In Transit" ? "orange" : "green";
		return `<span class="indicator-pill ${color}">${__(value)}</span>`;
	},
});
