// General Ledger: a Voucher Type filter (Day Book has one already), so a store can show only its Sales Invoices.
(() => {
	let report = frappe.query_reports["General Ledger"];
	let state = null;
	const add = (r) => {
		if (r && r.filters && !r.filters.some((f) => f.fieldname === "voucher_type")) {
			const at = r.filters.findIndex((f) => f.fieldname === "voucher_no");
			r.filters.splice(at < 0 ? r.filters.length : at + 1, 0, {
				fieldname: "voucher_type",
				label: __("Voucher Type"),
				fieldtype: "Select",
				options: "\nSales Invoice\nPurchase Invoice\nPayment Entry\nJournal Entry\nStock Entry\nDelivery Note\nPurchase Receipt",
			});
		}
		if (r && !r.__vibe_send) {
			r.__vibe_send = true;
			// a Branch store's bills: a "Send to" column before Voucher No, filled once the server has said which are sent
			r.get_datatable_options = (options) => {
				const qr = frappe.query_report;
				const at = (options.columns || []).findIndex((c) => (c.fieldname || c.id) === "voucher_no");
				if (!state || state.rows !== qr.data || at < 0) return options;
				options.columns = [...options.columns];
				options.columns.splice(at, 0, {
					id: "vibe_send", fieldname: "vibe_send", name: __("Send to {0}", [state.head]), width: 130, editable: false,
					format: (value, row, column, data) => {
						const is = data && data.party_type === "Customer" && state.invoices[data.voucher_no];
						if (!is) return "";
						return is === "sent" ? `<span class="text-muted">${__("Sent")}</span>`
							: `<button class="btn btn-primary btn-xs vibe-send-head" data-name="${frappe.utils.escape_html(data.voucher_no)}">${__("Submit")}</button>`;
					},
				});
				return options;
			};
			const was = r.after_refresh;
			r.after_refresh = (qr) => {
				was && was(qr);
				const rows = qr.data;
				const names = [...new Set((rows || []).filter((d) => d.voucher_type === "Sales Invoice" && d.party_type === "Customer").map((d) => d.voucher_no))];
				if (!names.length) return;
				frappe.xcall("sarkarneel531_erp.vibe_parts.report_filters.sends", { company: qr.get_filter_value("company"), invoices: names }).then((got) => {
					if (!got || !got.invoices || qr.data !== rows) return;
					state = { rows, ...got };
					if (qr.datatable) { qr.datatable.destroy(); qr.datatable = null; }
					qr.render_datatable();
				});
			};
		}
		return r;
	};
	// the Submit button: sends that invoice's customer dues to the head store
	$(document).off("click.vibesend").on("click.vibesend", ".vibe-send-head", function (e) {
		e.preventDefault();
		e.stopPropagation();
		const name = this.getAttribute("data-name");
		frappe.confirm(__("Send {0} to the head store? Its customer dues move there.", [name]), () =>
			frappe.call({
				method: "sarkarneel531_erp.vibe_parts.inter_store.send_to_head",
				args: { invoice: name },
				freeze: true,
				callback() {
					frappe.show_alert({ message: __("{0} sent", [name]), indicator: "green" });
					frappe.query_report.refresh();
				},
			})
		);
	});
	// ERPNext sets the report when it is opened, so the filter is added at that moment
	Object.defineProperty(frappe.query_reports, "General Ledger", {
		configurable: true,
		enumerable: true,
		get: () => report,
		set: (v) => { report = add(v); },
	});
	add(report);
})();
