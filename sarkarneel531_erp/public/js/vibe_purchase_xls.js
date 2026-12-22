// Purchase Invoice list: "Excel" > Import / Export in the Tally Purchase Register layout (purchase_xls.py). Viberp.
(() => {
	const settings = (frappe.listview_settings["Purchase Invoice"] = frappe.listview_settings["Purchase Invoice"] || {});
	const before = settings.onload;
	const esc = frappe.utils.escape_html;
	const M = "sarkarneel531_erp.vibe_parts.purchase_xls.";

	const table = (res) => {
		const rows = (res.invoices || []).map((p) => {
			const st = { ok: "Will import", skip: "Skip", error: "Refused", done: "Imported" }[p.status] || p.status;
			const col = { ok: "blue", skip: "gray", error: "red", done: "green" }[p.status] || "gray";
			const party = esc(p.party || "") + (p.new_supplier && p.status !== "done" ? ` <span class="text-muted">(${__("will create")})</span>` : "");
			return `<tr><td>${esc(p.inv)}</td><td>${esc(p.date || "")}</td><td>${party}</td><td class="text-right">${p.lines}</td>` +
				`<td class="text-right">${format_currency(p.total)}</td><td><span class="indicator-pill ${col}">${__(st)}</span>` +
				(p.name ? ` ${esc(p.name)}` : "") + (p.problems.length ? `<div class="small text-danger">${p.problems.map(esc).join("<br>")}</div>` : "") +
				`</td></tr>`;
		});
		const n = (s) => (res.invoices || []).filter((p) => p.status === s).length;
		return `<p>${__("Company")}: <b>${esc(res.company || "")}</b> &middot; ${__("to import")}: ${n("ok")} &middot; ${__("skip")}: ${n("skip")}` +
			` &middot; ${__("refused")}: ${n("error")}${n("done") ? " &middot; " + __("imported") + ": " + n("done") : ""}</p>` +
			`<div style="max-height:50vh;overflow:auto"><table class="table table-bordered table-sm vibe-pxls-preview"><tr><th>${__("Inv No")}</th>` +
			`<th>${__("Date")}</th><th>${__("Supplier")}</th><th class="text-right">${__("Lines")}</th><th class="text-right">${__("Total")}</th>` +
			`<th>${__("Status")}</th></tr>${rows.join("")}</table></div>`;
	};

	const open_import = (listview) => {
		let ready = false;
		const d = new frappe.ui.Dialog({
			title: __("Import purchase invoices from Excel"),
			fields: [
				{ fieldname: "file", fieldtype: "Attach", label: __("Excel file (.xlsx)"), reqd: 1,
				  onchange() { ready = false; preview(); } },
				{ fieldname: "submit", fieldtype: "Check", label: __("Submit after import"), default: 0 },
				{ fieldname: "out", fieldtype: "HTML" },
			],
			primary_action_label: __("Import"),
			primary_action(v) {
				if (!v.file) return;
				if (!ready) return frappe.msgprint(__("Wait for the preview first."));
				frappe.call({ method: M + "run_import", args: { file_url: v.file, submit: v.submit ? 1 : 0 }, freeze: true,
					freeze_message: __("Importing..."),
					callback(r) { ready = false; d.fields_dict.out.$wrapper.html(table(r.message || {})); d.get_primary_btn().prop("disabled", true); listview.refresh(); } });
			},
		});
		const preview = () => {
			const url = d.get_value("file");
			d.get_primary_btn().prop("disabled", false);
			if (!url) return d.fields_dict.out.$wrapper.html("");
			d.fields_dict.out.$wrapper.html(`<p class="text-muted">${__("Reading the file...")}</p>`);
			frappe.call({ method: M + "preview", args: { file_url: url },
				callback(r) { ready = true; d.fields_dict.out.$wrapper.html(table(r.message || {})); },
				error() { d.fields_dict.out.$wrapper.html(""); } });
		};
		d.show();
	};

	const export_xls = (listview) => {
		const names = listview.get_checked_items(true) || [];
		const q = new URLSearchParams({ filters: JSON.stringify(listview.get_filters_for_args() || []) });
		if (names.length) q.set("names", JSON.stringify(names));
		window.open(`/api/method/${M}export?${q.toString()}`);
	};

	settings.onload = function (listview) {
		if (typeof before === "function") before.call(this, listview);
		if (frappe.model.can_create("Purchase Invoice")) listview.page.add_inner_button(__("Import"), () => open_import(listview), __("Excel"));
		listview.page.add_inner_button(__("Export"), () => export_xls(listview), __("Excel"));
	};
})();
