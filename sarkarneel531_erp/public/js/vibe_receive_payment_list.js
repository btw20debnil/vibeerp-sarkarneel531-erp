// Sales Invoice list: a "Receive Payment" button. If a store (like RG Shop-1) has entered a payment to this store, they are
// listed first, each with the invoices it would clear; "Open" opens that payment (amount can be changed, then Submit).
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

	function show_pending(rows, listview) {
		const body = rows
			.map((r) => {
				const inv = (r.invoices || [])
					.filter((i) => i.clears > 0)
					.map((i) => `<li>${esc(i.name)} (${esc(i.date)}): ${money(i.outstanding)} due, this payment clears ${money(i.clears)}</li>`)
					.join("");
				return `<div style="margin-bottom:14px"><b>${esc(r.customer)}</b> paid <b>${money(r.amount)}</b>
					<span class="text-muted">(${esc(r.store_payment)}, ${esc(r.payment_date)})</span>
					<ul style="margin:6px 0 6px 16px">${inv || "<li>No open invoice</li>"}</ul>
					<button class="btn btn-primary btn-xs vibe-open-payment" data-name="${esc(r.name)}">${__("Open and receive")}</button></div>`;
			})
			.join("");
		const d = new frappe.ui.Dialog({
			title: __("Payments sent to you by stores"),
			fields: [{ fieldtype: "HTML", fieldname: "list", options: body }],
			secondary_action_label: __("Receive another payment"),
			secondary_action() {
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
