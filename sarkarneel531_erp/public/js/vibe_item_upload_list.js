// RG Spare: "Upload items" on the Item list. Pick a Tally item sheet (CSV or Excel, or the Tally item list as Excel
// with bold groups, italic items and indented aliases). Items already in the ERP get the aliases they miss; new items
// go through ERPNext's own Data Import with their group, unit, rate and aliases.
// A small sheet loads at once and its summary shows straight away. A big sheet runs in the background: the bar says
// when it is still waiting to start, and after WAIT_MS without a start the screen says the background jobs are stopped
// (a running worker picks a job up within seconds). If the job starts later anyway, the bar comes back by itself.
// A login limited to one item group (RG Panel) uploads into that group; names that belong to another store are listed.
// Viberp.
(() => {
	const settings = (frappe.listview_settings["Item"] = frappe.listview_settings["Item"] || {});
	const before = settings.onload;
	const esc = (s) => frappe.utils.escape_html(String(s ?? ""));
	const fmt = (n) => format_number(n || 0, null, 0);
	const TITLE = __("Uploading items");
	const WAIT_MS = 30000;
	let first = null; // result of the alias step, kept for the final summary
	let watching = null; // Data Import being followed
	let waiting = 0; // id of the big upload still waiting for its background job (0 = none)

	const list = (items) => (items && items.length ? `<ul>${items.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>` : "");

	const finish = (imp) => {
		frappe.hide_progress();
		const r = first || {};
		let rows = `<tr><td>${__("Items in the sheet")}</td><td class="text-right">${fmt(r.items_in_sheet)}</td></tr>`;
		if (r.groups_added) {
			rows += `<tr><td>${__("Item groups added")}</td><td class="text-right">${fmt(r.groups_added)}</td></tr>`;
		}
		rows += `<tr><td>${__("Already in the item list")}</td><td class="text-right">${fmt(r.existing)}</td></tr>
			<tr><td>${__("of those, given new aliases")}</td><td class="text-right">${fmt(r.updated)}</td></tr>`;
		if (imp) {
			rows += `<tr><td>${__("New items added")}</td><td class="text-right">${fmt(imp.imported)}</td></tr>
				<tr><td>${__("New items that failed")}</td><td class="text-right">${fmt(imp.failed)}</td></tr>`;
		}
		rows += `<tr><td>${__("Aliases added to existing items")}</td><td class="text-right">${fmt(r.aliases_added)}</td></tr>`;
		let html = `<table class="table table-bordered" style="max-width:460px">${rows}</table>`;
		if (r.unknown_groups?.length) html += `<p><b>${__("Groups not in the ERP (items put in the default group):")}</b></p>${list(r.unknown_groups)}`;
		if (r.other_store?.length) html += `<p><b>${__("Already in another store's items (not added, the name can exist only once):")}</b></p>${list(r.other_store)}`;
		if (r.unknown_units?.length) html += `<p><b>${__("Units not in the ERP (items given the default unit):")}</b></p>${list(r.unknown_units)}`;
		if (imp && imp.failed) {
			html += `<p>${__("See why each one failed in the import log:")} <a href="/app/data-import/${encodeURIComponent(r.data_import)}">${esc(r.data_import)}</a></p>`;
		}
		frappe.msgprint({ title: __("Items uploaded"), indicator: imp && imp.failed ? "orange" : "green", message: html, wide: true });
		first = watching = null;
		waiting = 0;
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
		waiting = 0; // the background job has started
		if (r.stage === "started") {
			frappe.show_progress(TITLE, 0, 1, __("Started: reading the sheet..."));
		} else if (r.stage === "aliases") {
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

	const wait_for_job = (count) => {
		const id = Date.now();
		waiting = id;
		frappe.show_progress(TITLE, 0, count, __("Waiting for the ERP to start the upload of {0} items...", [fmt(count)]));
		setTimeout(() => {
			if (waiting !== id) return;
			frappe.hide_progress();
			frappe.msgprint({
				title: __("Upload is waiting"),
				indicator: "orange",
				message: __(
					"The ERP's background jobs are not running, so the upload of {0} items hasn't started yet. Ask VibeERP to restart them: the upload is saved and starts by itself once they run. Don't upload the sheet again.",
					[fmt(count)]
				),
			});
		}, WAIT_MS);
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
						freeze_message: __("Loading the items..."),
						callback(r) {
							const m = r.message;
							if (!m) return;
							if (m.done) {
								first = m.result;
								finish(m.import);
							} else {
								wait_for_job(m.items_in_sheet);
							}
						},
					});
				},
			});
		});
	};
})();
