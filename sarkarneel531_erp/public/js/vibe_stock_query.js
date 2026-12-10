// Ready-made part: stock query (Viberp). A button on every voucher: the item's quantity in each warehouse.
(() => {
	if (!window.vibe_stock_listening) {
		window.vibe_stock_listening = true;
		document.addEventListener("focusin", (e) => {
			const name = e.target.closest?.(".grid-row")?.getAttribute("data-name");
			if (name) window.vibe_stock_row = name;
		}, true);
	}

	const open = (frm) => {
		const rows = frm.doc.items || [];
		const row = rows.find((r) => r.name === window.vibe_stock_row) || [...rows].reverse().find((r) => r.item_code);
		const d = new frappe.ui.Dialog({
			title: __("Stock Query"),
			fields: [
				{ fieldname: "item", label: __("Item"), fieldtype: "Link", options: "Item", default: row?.item_code, change: () => show() },
				{ fieldname: "stock", fieldtype: "HTML" },
			],
		});
		const show = async () => {
			const item = d.get_value("item");
			const box = d.fields_dict.stock.$wrapper;
			if (!item) return box.empty();
			const r = (await frappe.call("sarkarneel531_erp.vibe_parts.stock_query.stock", { item_code: item })).message;
			const esc = frappe.utils.escape_html;
			const body = r.rows.map((x) => `<tr><td>${esc(x.warehouse)}</td><td class="text-right">${format_number(x.actual_qty)}</td>` +
				`<td class="text-right">${format_number(x.reserved_qty)}</td></tr>`).join("");
			const total = r.rows.reduce((t, x) => t + flt(x.actual_qty), 0);
			box.html(body ? `<table class="table table-bordered"><tr><th>${__("Warehouse")}</th><th class="text-right">${__("In stock")} (${esc(r.uom || "")})</th>` +
				`<th class="text-right">${__("Reserved")}</th></tr>${body}<tr><th>${__("Total")}</th><th class="text-right">${format_number(total)}</th><th></th></tr></table>`
				: `<p class="text-muted">${__("No stock of this item in any warehouse.")}</p>`);
		};
		d.show();
		show();
	};

	window.vibe_stock_forms = window.vibe_stock_forms || {};
	for (const dt of ["Quotation", "Sales Order", "Delivery Note", "Sales Invoice", "POS Invoice", "Purchase Order", "Purchase Receipt", "Purchase Invoice",
		"Stock Entry", "Material Request", "Payment Entry", "Journal Entry"]) {
		if (window.vibe_stock_forms[dt]) continue;
		window.vibe_stock_forms[dt] = true;
		frappe.ui.form.on(dt, { refresh: (frm) => { frm.add_custom_button(__("Stock Query"), () => open(frm)); } });
	}
})();
