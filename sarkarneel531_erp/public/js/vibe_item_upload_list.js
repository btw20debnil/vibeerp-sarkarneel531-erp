// RG Spare: "Upload items" on the Item list. Pick a Tally item sheet (CSV or Excel). Items already in the ERP get the
// aliases they miss; new items go through ERPNext's own Data Import with their group, unit, rate and aliases.
// A progress bar runs through both steps, then a summary shows what happened. Viberp.
(() => {
	const settings = (frappe.listview_settings["Item"] = frappe.listview_settings["Item"] || {});
	const before = settings.onload;
	const esc = (s) => frappe.utils.escape_html(String(s ?? ""));
	const fmt = (n) => format_number(n || 0, null, 0);
	const TITLE = __("Uploading items");
	let first = null; // result of the alias step, kept for the final summary
	let watching = null; // Data Import being followed

	const list = (items) => (items && items.length ? `<ul>${items.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>` : "");

	const finish = (imp) => {
		frappe.hide_progress();
		const r = first || {};
		let rows = `<tr><td>${__("Items in the sheet")}</td><td class="text-right">${fmt(r.items_in_sheet)}</td></tr>
			<tr><td>${__("Already in the item list")}</td><td class="text-right">${fmt(r.existing)}</td></tr>
			<tr><td>${__("of those, given new aliases")}</td><td class="text-right">${fmt(r.updated)}</td></tr>`;
		if (imp) {
			rows += `<tr><td>${__("New items added")}</td><td class="text-right">${fmt(imp.imported)}</td></tr>
				<tr><td>${__("New items that failed")}</td><td class="text-right">${fmt(imp.failed)}</td></tr>`;
		}
		rows += `<tr><td>${__("Aliases added to existing items")}</td><td class="text-right">${fmt(r.aliases_added)}</td></tr>`;
		let html = `<table class="table table-bordered" style="max-width:460px">${rows}</table>`;
		if (r.unknown_groups?.length) html += `<p><b>${__("Groups not in the ERP (items put in the default group):")}</b></p>${list(r.unknown_groups)}`;
		if (r.unknown_units?.length) html += `<p><b>${__("Units not in the ERP (items given the default unit):")}</b></p>${list(r.unknown_units)}`;
		if (imp && imp.failed) {
			html += `<p>${__("See why each one failed in the import log:")} <a href="/app/data-import/${encodeURIComponent(r.data_import)}">${esc(r.data_import)}</a></p>`;
		}
		frappe.msgprint({ title: __("Items uploaded"), indicator: imp && imp.failed ? "orange" : "green", message: html, wide: true });
		first = watching = null;
		window.cur_list?.refresh?.();
	};

	const poll = (name) => {
		frappe.call({
			method: "sarkarneel531_erp.vibe_parts.item_upload.import_result",
			type: "GET",
			args: { data_import: name },
			callback(res) {
				const imp = res.message || {};
				if (watching !== name) return;
				if (["Pending", "Started", "", null, undefined].includes(imp.status)) {
					setTimeout(() => poll(name), 4000);
				} else {
					finish(imp);
				}
			},
		});
	};

	const on_upload = (r) => {
		if (r.stage === "aliases") {
			frappe.show_progress(TITLE, r.progress, r.total, __("Checking {0} of {1} items", [fmt(r.progress), fmt(r.total)]));
		} else if (r.stage === "failed") {
			frappe.hide_progress();
			frappe.msgprint({ title: __("Upload items"), indicator: "red", message: __("The upload stopped with an error. Check the sheet and try again.") });
		} else if (r.stage === "aliases_done") {
			first = r;
			if (!r.data_import) return finish(null);
			watching = r.data_import;
			frappe.show_progress(TITLE, 0, r.new_items, __("Adding {0} new items...", [fmt(r.new_items)]));
			poll(r.data_import);
		}
	};

	const on_import = (d) => {
		if (!watching || d.data_import !== watching || !d.total) return;
		frappe.show_progress(TITLE, d.current, d.total, __("Adding new items: {0} of {1}", [fmt(d.current), fmt(d.total)]));
	};

	if (!window.vibe_item_upload_bound) {
		window.vibe_item_upload_bound = true;
		frappe.realtime.on("vibe_item_upload", on_upload);
		frappe.realtime.on("data_import_progress", on_import);
	}

	settings.onload = function (listview) {
		if (typeof before === "function") before.call(this, listview);
		if (!frappe.model.can_create("Item")) return;
		listview.page.add_inner_button(__("Upload items"), () => {
			new frappe.ui.FileUploader({
				doctype: "Item",
				allow_multiple: false,
				make_attachments_public: false,
				restrictions: { allowed_file_types: [".csv", ".xlsx"] },
				on_success(file) {
					frappe.call({
						method: "sarkarneel531_erp.vibe_parts.item_upload.start",
						args: { file_url: file.file_url },
						freeze: true,
						freeze_message: __("Reading the sheet..."),
						callback(r) {
							if (!r.message) return;
							frappe.show_progress(TITLE, 0, r.message.items_in_sheet, __("Starting {0} items...", [fmt(r.message.items_in_sheet)]));
						},
					});
				},
			});
		});
	};
})();
