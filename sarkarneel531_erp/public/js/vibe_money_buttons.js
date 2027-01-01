// The money buttons on top of the lists: Payment Entry, Sales Invoice and Purchase Invoice.
// - Store Transaction > Send money / Receive money: a store sends money to another store, which receives it
//   (store_transaction.py).
// - Payment Entry: Payment (F5), Receive (F6), Vouchers only. Sales Invoice: Receive Payment. Purchase Invoice: Pay Supplier.
//   They open the same Receive / Payment voucher; a list filtered to one customer or supplier fills that party in.
// Loaded on every page: it waits for the list, however long it takes to open.
(() => {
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

	// ---- the buttons ----------------------------------------------------------------------------------------------
	const JE = "Journal Entry";
	const voucher = (mode, kind, party) => frappe.new_doc(JE, { custom_tally_mode: mode }).then(() => {
		if (!party || !window.cur_frm || cur_frm.doctype !== JE || !cur_frm.is_new()) return;
		const row = (cur_frm.doc.accounts || [])[0] || cur_frm.add_child("accounts");
		row.custom_ledger_type = kind;
		frappe.model.set_value(row.doctype, row.name, "custom_ledger", party).then(() => cur_frm.refresh_field("accounts"));
	});
	// the one party the list is filtered to, if any
	const filtered = (l, field) => ((l.get_filters_for_args() || []).find((f) => f[1] === field && f[2] === "=" && f[3]) || [])[3];
	const LISTS = {
		"Payment Entry": (l) => {
			l.page.add_inner_button(__("Payment (F5)"), () => { voucher("Payment"); });
			l.page.add_inner_button(__("Receive (F6)"), () => { voucher("Receive"); });
			l.page.add_inner_button(__("Vouchers only"), () => { l.filter_area.add([["Payment Entry", "custom_voucher_no", "is", "set"]]); });
		},
		"Sales Invoice": (l) => l.page.add_inner_button(__("Receive Payment"), () => { voucher("Receive", "Customer", filtered(l, "customer")); }),
		"Purchase Invoice": (l) => l.page.add_inner_button(__("Pay Supplier"), () => { voucher("Payment", "Supplier", filtered(l, "supplier")); }),
	};
	const add = (l) => {
		l.page.vibe_money = true;
		if (!frappe.model.can_create("Payment Entry")) return;
		// a small window keeps the buttons on top too, on a second line (Frappe moves them into the "..." menu)
		l.page.custom_actions.removeClass("hidden-md");
		l.page.wrapper.addClass("vibe-money");
		if (frappe.model.can_create(JE)) LISTS[l.doctype](l);
		frappe.xcall(_stx + "info").then((info) => {
			if (!info || !info.mode) return;
			const open = (show) => { frappe.xcall(_stx + "info").then((now) => show(now || {}, l)); };
			l.page.add_inner_button(__("Send money"), () => open(store_transaction_send), __("Store Transaction"));
			l.page.add_inner_button(__("Receive money"), () => open(store_transaction_receive), __("Store Transaction"));
		});
	};
	$(`<style>@media (min-width: 576px) and (max-width: 1199px) {
		.vibe-money .page-head, .vibe-money .page-head .container, .vibe-money .page-head-content { height: auto !important; min-height: var(--page-head-height); }
		.vibe-money .page-head-content { flex-wrap: wrap !important; row-gap: 6px; padding-block: 6px; }
		.vibe-money .page-head .page-actions { flex-wrap: wrap !important; row-gap: 6px; height: auto !important; max-width: 100%; min-width: 0; margin-left: auto; justify-content: flex-end; }
		.vibe-money .page-head .custom-actions { flex-wrap: wrap !important; row-gap: 6px; height: auto !important; justify-content: flex-end; }
	}</style>`).appendTo(document.head);
	let timer = null;
	const watch = () => {
		clearInterval(timer);
		let tries = 0;
		timer = setInterval(() => {
			const [view, doctype] = frappe.get_route() || [];
			if ((view && (view !== "List" || !LISTS[doctype])) || ++tries > 400) return clearInterval(timer);
			const l = window.cur_list;
			if (!l || l.doctype !== doctype || !l.page || !l.filter_area) return;
			clearInterval(timer);
			if (!l.page.vibe_money) add(l);
		}, 150);
	};
	if (frappe.router && frappe.router.on) frappe.router.on("change", watch);
	$(document).on("page-change", watch);
	watch();
})();
