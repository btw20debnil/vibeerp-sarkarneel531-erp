// Sales Invoice list: a "Receive Payment" button. If a store (like RG Shop-1) has entered a payment to this store, the
// cash it sent is listed (count it, change the amount if needed, Submit) next to "Receive from a customer", which opens the
// small Customer Payment form for any customer.
// Otherwise it opens the small Customer Payment form (customer name + amount). If the list is filtered to one customer,
// that customer is filled in. Viberp.
(() => {
	const settings = (frappe.listview_settings["Sales Invoice"] = frappe.listview_settings["Sales Invoice"] || {});
	const before = settings.onload;
	const money = (v) => format_currency(v || 0);
	const esc = (t) => frappe.utils.escape_html(t || "");

	function blank(listview) {
		const hit = (listview.get_filters_for_args() || []).find((f) => f[1] === "customer" && f[2] === "=" && f[3]);
		frappe.new_doc("Customer Payment", hit ? { customer: hit[3] } : {});
	}

	// Receive Payment always offers both: cash a store sent (waiting to be counted) and a payment from any customer
	function show_pending(rows, listview) {
		const body = rows
			.map((r) => `<div style="margin-bottom:10px"><b>${esc(r.customer)}</b> sent <b>${money(r.amount)}</b>
				<span class="text-muted">(${esc(r.payment_date)})</span>
				<button class="btn btn-primary btn-xs vibe-open-payment" style="margin-left:8px" data-name="${esc(r.name)}">${__("Receive")}</button></div>`)
			.join("");
		const d = new frappe.ui.Dialog({
			title: __("Receive Payment"),
			fields: [
				{ fieldtype: "HTML", fieldname: "list", options: `<p class="text-muted">${__("Cash sent to you by stores, waiting to be received")}</p>${body}` },
			],
			primary_action_label: __("Receive from a customer"),
			primary_action() {
				d.hide();
				blank(listview);
			},
		});
		d.show();
		d.$wrapper.on("click", ".vibe-open-payment", function () {
			const name = this.getAttribute("data-name");
			d.hide();
			frappe.set_route("Form", "Customer Payment", name);
		});
	}

	settings.onload = function (listview) {
		if (typeof before === "function") before.call(this, listview);
		if (!frappe.model.can_create("Customer Payment")) return;
		listview.page.add_inner_button(__("Receive Payment"), () => {
			frappe.call({
				method: "sarkarneel531_erp.vibe_parts.store_payment.pending",
				type: "GET",
				callback(r) {
					const rows = r.message || [];
					if (rows.length) show_pending(rows, listview);
					else blank(listview);
				},
				error() {
					blank(listview);
				},
			});
		});
	};
})();
