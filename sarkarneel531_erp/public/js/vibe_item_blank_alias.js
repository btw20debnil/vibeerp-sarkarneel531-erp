// Item form: typing the item name leaves one empty row in "Other names (alias)", and Save then refuses ("Alias is required in
// every row"). Empty alias rows are dropped just before the check, so a new item saves with no alias. Viberp.
frappe.ui.form.on("Item", {
	validate(frm) {
		const rows = frm.doc.custom_alias_rows || [];
		const keep = rows.filter((r) => (r.alias_name || "").trim());
		if (keep.length !== rows.length) {
			frm.doc.custom_alias_rows = keep.map((r, i) => Object.assign(r, { idx: i + 1 }));
			frm.refresh_field("custom_alias_rows");
		}
	},
});
