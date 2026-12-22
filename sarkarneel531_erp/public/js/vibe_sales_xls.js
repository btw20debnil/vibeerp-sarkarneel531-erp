// Sales Invoice list: "Excel" > "Import" / "Export" in the Tally sales register layout (vibe_parts/sales_xls.py). Viberp.
(() => {
	const settings = (frappe.listview_settings["Sales Invoice"] = frappe.listview_settings["Sales Invoice"] || {});
	const before = settings.onload;
	const M = "sarkarneel531_erp.vibe_parts.sales_xls.";
	const esc = frappe.utils.escape_html;
	const money = (v) => format_currency(v || 0);

	const table = (data) => {
		const inv = data.invoices || [];
		if (!inv.length) return `<p class="text-muted">${__("No invoices found in the sheet.")}</p>`;
		const n = (s) => inv.filter((d) => d.status === s).length;
		const rows = inv
			.map((d) => {
				const tag = d.status === "ok" ? `<span class="indicator-pill green">${__("Will import")}</span>`
					: d.status === "skip" ? `<span class="indicator-pill gray">${__("Skip")}</span>`
					: `<span class="indicator-pill red">${__("Refused")}</span>`;
				const party = esc(d.party || "") + (d.new_customer && d.status === "ok" ? ` <span class="text-muted">(${__("will create")})</span>` : "");
				return `<tr><td>${esc(d.inv_no)}</td><td>${esc(d.date || "")}</td><td>${party}</td><td class="text-right">${d.lines.length}</td>
					<td class="text-right">${money(d.total)}</td><td>${tag}<div class="small text-muted">${esc((d.problems || []).join("; "))}</div></td></tr>`;
			})
			.join("");
		return `<p>${__("Company")}: <b>${esc(data.company)}</b> &middot; ${__("{0} to import, {1} skipped, {2} refused", [n("ok"), n("skip"), n("error")])}</p>
			<div style="max-height:50vh;overflow:auto"><table class="table table-bordered table-sm vibe-sxls-preview">
			<thead><tr><th>${__("Inv No")}</th><th>${__("Date")}</th><th>${__("Customer")}</th><th>${__("Lines")}</th><th>${__("Total")}</th><th></th></tr></thead>
			<tbody>${rows}</tbody></table></div>`;
	};

	const open_import = (listview) => {
		let file_url = null;
		const d = new frappe.ui.Dialog({
			title: __("Import sales invoices from Excel"),
			size: "large",
			fields: [
				{ fieldtype: "HTML", fieldname: "hint", options: `<p class="text-muted">${__("Sales register sheet: S. No., Inv No, Educational (date), Ref No., Customer Name, Stock Item Name, Alias, Quality, Qty, Rate, Amount. One draft invoice is made per Inv No.")}</p>` },
				{
					fieldtype: "Attach", fieldname: "file", label: __("Excel file (.xlsx)"),
					options: { restrictions: { allowed_file_types: [".xlsx", ".xls"] }, make_attachments_public: false },
					onchange() {
						file_url = d.get_value("file");
						d.fields_dict.preview.$wrapper.html("");
						d.get_primary_btn().prop("disabled", true);
						if (!file_url) return;
						frappe.call({
							method: M + "preview", args: { file_url }, freeze: true, freeze_message: __("Reading the sheet..."),
							callback(r) {
								const data = r.message || {};
								d.fields_dict.preview.$wrapper.html(table(data));
								d.get_primary_btn().prop("disabled", !(data.invoices || []).some((x) => x.status === "ok"));
							},
						});
					},
				},
				{ fieldtype: "Check", fieldname: "submit", label: __("Submit after import"), default: 0 },
				{ fieldtype: "HTML", fieldname: "preview" },
			],
			primary_action_label: __("Import"),
			primary_action(values) {
				if (!file_url) return;
				frappe.call({
					method: M + "run_import", args: { file_url, submit: values.submit ? 1 : 0 }, freeze: true, freeze_message: __("Importing..."),
					callback(r) {
						const m = r.message || {};
						d.hide();
						const fails = (m.failed || []).map((f) => `<li>${esc(f.inv_no)}: ${esc(f.error)}</li>`).join("");
						frappe.msgprint({
							title: __("Import done"),
							indicator: (m.failed || []).length ? "orange" : "green",
							message: `<p>${__("{0} made, {1} skipped (already imported), {2} not imported.", [(m.made || []).length, (m.skipped || []).length, (m.failed || []).length])}</p>${fails ? `<ul>${fails}</ul>` : ""}`,
						});
						listview.refresh();
					},
				});
			},
		});
		d.get_primary_btn().prop("disabled", true);
		d.show();
	};

	const do_export = (listview) => {
		const names = listview.get_checked_items(true) || [];
		const filters = listview.get_filters_for_args ? listview.get_filters_for_args() : listview.filter_area.get();
		const url = "/api/method/" + M + "export?" + new URLSearchParams({ filters: JSON.stringify(filters || []), names: JSON.stringify(names) }).toString();
		window.open(url);
	};

	settings.onload = function (listview) {
		if (typeof before === "function") before.call(this, listview);
		if (listview.__vibe_sales_xls) return;
		listview.__vibe_sales_xls = true;
		if (frappe.model.can_create("Sales Invoice")) listview.page.add_inner_button(__("Import"), () => open_import(listview), __("Excel"));
		listview.page.add_inner_button(__("Export"), () => do_export(listview), __("Excel"));
	};
})();
