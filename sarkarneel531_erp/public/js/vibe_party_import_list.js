// RG Spare: "Import customers" on the Customer list and "Import suppliers" on the Supplier list.
// 1. "Download blank sheet" gives an Excel sheet with just the columns that matter (made by ERPNext's own Data Import).
// 2. "Upload filled sheet" takes that sheet (Excel or CSV), hands it to ERPNext's own Data Import (Insert New Records)
//    and opens the import, which shows the progress, each row's result and why a row failed.
// Existing customers or suppliers are never changed: a name that already exists is reported as failed.
(() => {
	const SETUP = {
		Customer: {
			button: __("Import customers"),
			fields: ["customer_name", "customer_type", "customer_group", "territory", "gstin", "pan"],
			hint: __("Customer Name is the only must. Customer Group and Territory are best filled in."),
		},
		Supplier: {
			button: __("Import suppliers"),
			fields: ["supplier_name", "supplier_group", "gstin", "pan"],
			hint: __("Supplier Name is the only must."),
		},
	};

	const template_url = (doctype, fields) =>
		"/api/method/frappe.core.doctype.data_import.data_import.download_template?" +
		new URLSearchParams({
			doctype,
			export_fields: JSON.stringify({ [doctype]: fields }),
			export_records: "blank_template",
			file_type: "Excel",
		}).toString();

	const start_import = (doctype, file_url) => {
		frappe.call({
			method: "frappe.client.insert",
			args: { doc: { doctype: "Data Import", reference_doctype: doctype, import_type: "Insert New Records", import_file: file_url } },
			freeze: true,
			freeze_message: __("Checking the sheet..."),
			callback(r) {
				const name = r.message && r.message.name;
				if (!name) return;
				frappe.call({
					method: "frappe.core.doctype.data_import.data_import.form_start_import",
					args: { data_import: name },
					freeze: true,
					freeze_message: __("Starting the import..."),
					callback() {
						frappe.set_route("Form", "Data Import", name);
					},
				});
			},
		});
	};

	const open_dialog = (doctype) => {
		const cfg = SETUP[doctype];
		const d = new frappe.ui.Dialog({
			title: cfg.button,
			fields: [
				{ fieldtype: "HTML", fieldname: "steps", options: `<p><b>1.</b> ${__("Download the blank sheet and fill it in.")}</p><p class="text-muted">${cfg.hint}</p>` },
				{
					fieldtype: "Button",
					fieldname: "download",
					label: __("Download blank sheet"),
					click: () => window.open(template_url(doctype, cfg.fields)),
				},
				{ fieldtype: "HTML", fieldname: "steps2", options: `<p style="margin-top:12px"><b>2.</b> ${__("Upload the filled sheet.")}</p>` },
				{
					fieldtype: "Button",
					fieldname: "upload",
					label: __("Upload filled sheet"),
					click: () => {
						d.hide();
						new frappe.ui.FileUploader({
							doctype,
							allow_multiple: false,
							make_attachments_public: false,
							restrictions: { allowed_file_types: [".csv", ".xlsx"] },
							on_success(file) {
								start_import(doctype, file.file_url);
							},
						});
					},
				},
			],
		});
		d.show();
	};

	// This file is loaded for both lists; a list's settings are wrapped only once.
	Object.keys(SETUP).forEach((doctype) => {
		const settings = (frappe.listview_settings[doctype] = frappe.listview_settings[doctype] || {});
		if (settings.vibe_party_import) return;
		settings.vibe_party_import = 1;
		const before = settings.onload;
		settings.onload = function (listview) {
			if (typeof before === "function") before.call(this, listview);
			if (!frappe.model.can_create(doctype)) return;
			listview.page.add_inner_button(SETUP[doctype].button, () => open_dialog(doctype));
		};
	});
})();
