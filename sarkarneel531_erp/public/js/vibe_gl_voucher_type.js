// General Ledger: a Voucher Type filter (Day Book has one already), so a store can show only its Sales Invoices.
(() => {
	let report = frappe.query_reports["General Ledger"];
	const add = (r) => {
		if (r && r.filters && !r.filters.some((f) => f.fieldname === "voucher_type")) {
			const at = r.filters.findIndex((f) => f.fieldname === "voucher_no");
			r.filters.splice(at < 0 ? r.filters.length : at + 1, 0, {
				fieldname: "voucher_type",
				label: __("Voucher Type"),
				fieldtype: "Select",
				options: "\nSales Invoice\nPurchase Invoice\nPayment Entry\nJournal Entry\nStock Entry\nDelivery Note\nPurchase Receipt\nCustomer Payment\nSupplier Payment",
			});
		}
		if (r && !r.__vibe_fmt) {
			r.__vibe_fmt = true;
			const prev = r.formatter;
			r.formatter = function (value, row, column, data, default_formatter) {
				if (column && column.fieldname === "vibe_send") {
					if (value === "sent") return `<span class="text-muted">${__("Sent")}</span>`;
					if (typeof value === "string" && value.startsWith("send:"))
						return `<button class="btn btn-primary btn-xs vibe-send-head" data-name="${frappe.utils.escape_html(value.slice(5))}">${__("Submit")}</button>`;
					return "";
				}
				return prev ? prev.apply(this, arguments) : default_formatter(value, row, column, data);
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
