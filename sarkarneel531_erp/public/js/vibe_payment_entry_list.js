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
	const bal = (n) => flt((info.accounts.find((a) => a.name === n) || {}).balance);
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
				change() {
					const n = d.get_value("paid_from");
					d.set_df_property("reference_no", "reqd", kind(n) === "Bank" ? 1 : 0);
					d.set_df_property("paid_from", "description",
						__("Available balance: {0}", ["<b>" + format_currency(bal(n), info.currency) + "</b>"]));
				},
			},
			{ fieldname: "reference_no", label: __("Reference No"), fieldtype: "Data", description: __("Required for a bank account") },
		],
		primary_action_label: __("Send"),
		primary_action(v) {
			if (flt(v.amount) > bal(v.paid_from)) {
				frappe.msgprint({
					title: __("Not enough money"), indicator: "red",
					message: __("Not enough money in {0}: balance {1}, paying {2}.", [v.paid_from.bold(),
						format_currency(bal(v.paid_from), info.currency), format_currency(v.amount, info.currency)]),
				});
				return;
			}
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
	const esc = frappe.utils.escape_html;
	const accounts = info.accounts.map((a) => a.name);
	const kind = (n) => (info.accounts.find((a) => a.name === n) || {}).account_type;
	const rows = info.pending || [];
	const by_bank = (r) => (r.via || "").toLowerCase() === "bank";
	const cash = info.default_cash || accounts.find((n) => kind(n) === "Cash") || accounts[0];
	const bank = info.default_bank || accounts.find((n) => kind(n) === "Bank") || cash;
	const d = new frappe.ui.Dialog({
		title: __("Receive money"),
		size: "large",
		fields: [
			{ fieldname: "list", fieldtype: "HTML" },
			{
				fieldname: "paid_to", label: __("Received in"), fieldtype: "Select", reqd: rows.length ? 1 : 0,
				options: accounts.join("\n"), default: cash, hidden: rows.length ? 0 : 1,
				description: __("Cash or bank account of {0}", [info.company]),
			},
		],
		primary_action_label: __("Receive selected"),
		primary_action(v) {
			const names = checked().map((r) => r.name);
			if (!names.length) return frappe.msgprint(__("Tick the payments you are receiving."));
			frappe.call({
				method: _stx + "receive_many", type: "POST", freeze: true,
				args: { payment_entries: JSON.stringify(names), paid_to: v.paid_to },
				callback(r) {
					if (!r.message) return;
					d.hide();
					frappe.show_alert({ message: __("Received {0} payment(s): {1}", [r.message.received.length, format_currency(r.message.total)]), indicator: "green" });
					listview.refresh();
				},
			});
		},
	});
	const $w = d.fields_dict.list.$wrapper;
	const checked = () => [...$w.find(".vibe-stx-rx:checked")].map((el) => rows[+el.value]);
	let touched = false;
	const refresh = () => {
		const sel = checked();
		const total = sel.reduce((t, r) => t + flt(r.paid_amount), 0);
		$w.find(".vibe-stx-total").text(`${__("Selected")}: ${sel.length} · ${__("Total")}: ${format_currency(total)}`);
		$w.find(".vibe-stx-all").prop("checked", sel.length === rows.length);
		if (!touched && sel.length) d.set_value("paid_to", sel.every(by_bank) ? bank : cash);
	};
	$w.html(rows.length
		? `<table class="table table-bordered"><tr><th><input type="checkbox" class="vibe-stx-all" checked title="${__("Select all")}"></th>` +
		  `<th>${__("Store")}</th><th>${__("Date")}</th><th class="text-right">${__("Amount")}</th><th>${__("Cash / Bank")}</th><th>${__("Reference")}</th></tr>` +
		  rows.map((r, i) => `<tr><td><input type="checkbox" class="vibe-stx-rx" value="${i}" checked></td><td>${esc(r.store || "")}</td>` +
			`<td>${esc(frappe.datetime.str_to_user(r.posting_date))}</td><td class="text-right">${format_currency(r.paid_amount)}</td>` +
			`<td>${by_bank(r) ? __("Bank") : __("Cash")}</td><td>${esc(r.reference_no || "")}</td></tr>`).join("") +
		  `</table><p class="vibe-stx-total text-right" style="font-weight:600"></p>`
		: `<p class="text-muted">${__("No store payments waiting.")}</p>`);
	$w.on("change", ".vibe-stx-all", function () { $w.find(".vibe-stx-rx").prop("checked", this.checked); refresh(); });
	$w.on("change", ".vibe-stx-rx", refresh);
	d.show();
	if (rows.length) {
		refresh();
		d.fields_dict.paid_to.$input.on("change", () => { touched = true; });
	} else {
		d.get_primary_btn().hide();
	}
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
