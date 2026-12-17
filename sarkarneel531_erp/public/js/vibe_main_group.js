// Item form: Main group sits beside Item Group, always visible but not typed into;
// it shows the group above the Item Group as soon as that is picked (the server fills it on save too).
(() => {
	const lock = (frm) => {
		const f = frm.fields_dict.main_group;
		if (f && f.$input) f.$input.prop("readonly", true).css("cursor", "default");
	};

	const parent_of = async (group) =>
		(await frappe.db.get_value("Item Group", group, "parent_item_group"))?.message?.parent_item_group || null;

	const main_group_of = async (group) => {
		let g = group;
		for (let i = 0; g && i < 20; i++) {
			const parent = await parent_of(g);
			if (!parent) return g;
			if (!(await parent_of(parent))) return g;
			g = parent;
		}
		return g;
	};

	// the whole path of the group, e.g. RG Panel > MD > IPD MD, so the store group is visible on the form
	const show_path = async (frm) => {
		frm.set_intro("");
		if (!frm.doc.item_group) return;
		const path = [];
		let g = frm.doc.item_group;
		for (let i = 0; g && i < 20; i++) {
			if (g === "All Item Groups") break;
			path.unshift(g);
			g = await parent_of(g);
		}
		if (path.length) frm.set_intro(__("Group path") + ": " + path.map(frappe.utils.escape_html).join(" &rsaquo; "), "blue");
	};

	frappe.ui.form.on("Item", {
		refresh(frm) {
			lock(frm);
			show_path(frm);
		},
		onload_post_render: lock,
		async item_group(frm) {
			const main = frm.doc.item_group ? await main_group_of(frm.doc.item_group) : null;
			if ((frm.doc.main_group || null) !== main) await frm.set_value("main_group", main);
			show_path(frm);
			lock(frm);
		},
	});
})();
