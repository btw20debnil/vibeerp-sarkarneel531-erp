// Payment Entry list: no ID column (the Voucher No and title say which entry it is). Column order: tally_voucher.setup.
frappe.listview_settings["Payment Entry"] = frappe.listview_settings["Payment Entry"] || {};
frappe.listview_settings["Payment Entry"].hide_name_column = true;

// Store Transaction: a store sends money to the head store; the head store receives it (store_transaction.py).
const _stx = "sarkarneel531_erp.vibe_parts.store_transaction.";
const _stx_done = (r, listview) => {
	const m = r.message;
	frappe.show_alert({ message: m.draft ? __("Sent ({0}). {1} will see it as a draft to receive.", [m.name, m.to || ""]) : __("Received: {0}", [m.name]), indicator: "green" });
	listview.refresh();
};

function store_transaction_send(info, listview) {
	const accounts = info.accounts.map((a) => a.name);
	const kind = (n) => (info.accounts.find((a) => a.name === n) || {}).account_type;
	const d = new frappe.ui.Dialog({
		title: __("Send money"),
		fields: [
			{
				fieldname: "to_company", label: __("Send to store"), fieldtype: "Select", reqd: 1,
				options: info.stores.map((x) => ({ value: x.company, label: x.store })),
				default: (info.stores[0] || {}).company,
			},
			{ fieldname: "amount", label: __("Amount"), fieldtype: "Currency", reqd: 1 },
			{ fieldname: "posting_date", label: __("Date"), fieldtype: "Date", default: frappe.datetime.get_today(), reqd: 1 },
			{
				fieldname: "paid_from", label: __("Pay from"), fieldtype: "Select", reqd: 1,
				options: accounts.join("\n"), default: info.default_cash || accounts[0],
				description: __("Cash or bank account of {0}", [info.company]),
				change() { d.set_df_property("reference_no", "reqd", kind(d.get_value("paid_from")) === "Bank" ? 1 : 0); },
			},
			{ fieldname: "reference_no", label: __("Reference No"), fieldtype: "Data", description: __("Required for a bank account") },
		],
		primary_action_label: __("Send"),
		primary_action(v) {
			frappe.call({
				method: _stx + "send", type: "POST", args: v, freeze: true,
				callback(r) { if (r.message) { d.hide(); _stx_done(r, listview); } },
			});
		},
	});
	d.show();
	d.fields_dict.paid_from.df.change();
}

function store_transaction_receive(info, listview) {
	const accounts = info.accounts.map((a) => a.name);
	const kind = (n) => (info.accounts.find((a) => a.name === n) || {}).account_type;
	let rows = info.pending || [];
	const label = (r) => `${r.store} sent ${format_currency(r.paid_amount)} by ${(r.via || "cash").toLowerCase()} on ${frappe.datetime.str_to_user(r.posting_date)}${r.reference_no ? " (" + r.reference_no + ")" : ""}`;
	const d = new frappe.ui.Dialog({
		title: __("Receive money"),
		fields: [
			{ fieldname: "pending_html", fieldtype: "HTML" },
			{
				fieldname: "payment_entry", label: __("Payment sent"), fieldtype: "Select", reqd: 1,
				options: rows.map((r) => ({ value: r.name, label: label(r) })),
				change() {
					const r = rows.find((x) => x.name === d.get_value("payment_entry"));
					if (!r) return;
					d.set_value("amount", r.paid_amount);
					d.set_value("paid_to", r.paid_to || accounts[0]);
				},
			},
			{ fieldname: "amount", label: __("Amount"), fieldtype: "Currency", reqd: 1 },
			{
				fieldname: "paid_to", label: __("Received in"), fieldtype: "Select", reqd: 1, options: accounts.join("\n"),
				description: __("Cash or bank account of {0}", [info.company]),
			},
		],
		primary_action_label: __("Receive"),
		primary_action(v) {
			frappe.call({
				method: _stx + "receive", type: "POST", args: { payment_entry: v.payment_entry, paid_to: v.paid_to, amount: v.amount },
				freeze: true,
				callback(r) { if (r.message) { d.hide(); _stx_done(r, listview); } },
			});
		},
	});
	d.fields_dict.pending_html.$wrapper.html(rows.length ? "" : `<p class="text-muted">${__("No store payments waiting.")}</p>`);
	d.show();
	if (rows.length) { d.set_value("payment_entry", rows[0].name); d.fields_dict.payment_entry.df.change(); }
}

const _stx_prev_onload = frappe.listview_settings["Payment Entry"].onload;
frappe.listview_settings["Payment Entry"].onload = function (listview) {
	if (_stx_prev_onload) _stx_prev_onload.call(this, listview);
	frappe.call({
		method: _stx + "info",
		callback(r) {
			const info = r.message || {};
			if (!info.mode) return;
			const open = (which) => frappe.call({
				method: _stx + "info",
				callback(r2) {
					const i = r2.message || {};
					if (which === "send") store_transaction_send(i, listview);
					else store_transaction_receive(i, listview);
				},
			});
			listview.page.add_inner_button(__("Send money"), () => open("send"), __("Store Transaction"));
			listview.page.add_inner_button(__("Receive money"), () => open("receive"), __("Store Transaction"));
		},
	});
};
