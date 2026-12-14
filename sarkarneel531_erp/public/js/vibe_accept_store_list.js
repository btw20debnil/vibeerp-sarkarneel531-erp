// Purchase Invoice list: "Accept from Store". Lists the sales invoices another store made to this store that are not yet
// accepted (the goods in transit); the ones ticked become purchase invoices into this store. Viberp.
(() => {
	const settings = (frappe.listview_settings["Purchase Invoice"] = frappe.listview_settings["Purchase Invoice"] || {});
	const before = settings.onload;
	const esc = frappe.utils.escape_html;

	const open = (listview) => {
		const d = new frappe.ui.Dialog({
			title: __("Accept invoices from another store"),
			fields: [
				{ fieldname: "store", fieldtype: "Link", options: "Warehouse", label: __("Receiving store"), reqd: 1, change: () => load() },
				{ fieldname: "list", fieldtype: "HTML" },
			],
			primary_action_label: __("Accept selected"),
			primary_action() {
				const names = [...d.$wrapper.find(".vibe-accept:checked")].map((el) => el.value);
				if (!names.length) return frappe.msgprint(__("Tick the invoices you are accepting."));
				frappe.call({
					method: "sarkarneel531_erp.vibe_parts.store_transfer.accept",
					args: { store: d.get_value("store"), names: JSON.stringify(names) },
					freeze: true,
					callback(r) {
						d.hide();
						const done = (r.message || []).map((x) => `${esc(x.sales_invoice)} → ${esc(x.purchase_invoice)}`).join("<br>");
						frappe.msgprint({ title: __("Accepted"), indicator: "green", message: done });
						listview.refresh();
					},
				});
			},
		});
		const load = () => {
			const store = d.get_value("store");
			const box = d.fields_dict.list.$wrapper;
			if (!store) return box.empty();
			frappe.call({
				method: "sarkarneel531_erp.vibe_parts.store_transfer.pending",
				type: "GET",
				args: { store },
				callback(r) {
					const rows = r.message || [];
					box.html(rows.length
						? `<table class="table table-bordered"><tr><th></th><th>${__("Invoice")}</th><th>${__("From")}</th><th>${__("Date")}</th>` +
						  `<th class="text-right">${__("Qty")}</th><th class="text-right">${__("Amount")}</th></tr>` +
						  rows.map((x) => `<tr><td><input type="checkbox" class="vibe-accept" value="${esc(x.name)}" checked></td><td>${esc(x.name)}</td>` +
							`<td>${esc(x.seller)}</td><td>${esc(x.posting_date)}</td><td class="text-right">${format_number(x.qty)}</td>` +
							`<td class="text-right">${format_currency(x.total)}</td></tr>`).join("") + "</table>"
						: `<p class="text-muted">${__("No invoices waiting for this store.")}</p>`);
				},
			});
		};
		d.show();
		frappe.call({
			method: "sarkarneel531_erp.vibe_parts.purchase_store.my_store",
			type: "GET",
			args: { company: frappe.defaults.get_user_default("Company") || (frappe.boot.sysdefaults || {}).company },
			callback(r) {
				if (!r.message) return;
				d.set_value("store", r.message);
				d.set_df_property("store", "read_only", 1);
			},
		});
	};

	settings.onload = function (listview) {
		if (typeof before === "function") before.call(this, listview);
		if (!frappe.model.can_create("Purchase Invoice")) return;
		listview.page.add_inner_button(__("Accept from Store"), () => open(listview));
	};
})();
