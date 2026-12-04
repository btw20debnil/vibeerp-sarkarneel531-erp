// Ready-made part: the name an item was billed as (Viberp). Typing an alias to pick an item puts that alias in "Billed as".
(() => {
	const norm = (s) => (s || "").toLowerCase().replace(/[\s\-_./\\,()\[\]{}+&#*:;'"|]+/g, "");
	const names = (text) => (text || "").split(/[\n;]+/).map((s) => s.trim()).filter(Boolean);
	const aliasesOf = async (code) => names((await frappe.db.get_value("Item", code, "custom_aliases")).message?.custom_aliases);

	if (!window.vibe_alias_listening) {
		window.vibe_alias_listening = true;
		// what was typed to find the item (the field holds the item code once picked)
		document.addEventListener("input", (e) => {
			if (e.target.closest?.('[data-fieldname="item_code"]')) window.vibe_item_typed = e.target.value;
		}, true);
		// the list of this row's other names, offered in "Billed as"
		document.addEventListener("focusin", async (e) => {
			const cell = e.target.closest?.('[data-fieldname="custom_billed_as"]');
			const name = cell?.closest(".grid-row")?.getAttribute("data-name");
			if (!name || !window.cur_frm?.fields_dict?.items) return;
			const row = cur_frm.fields_dict.items.grid.grid_rows_by_docname[name];
			const control = row?.on_grid_fields_dict?.custom_billed_as || row?.grid_form?.fields_dict?.custom_billed_as;
			if (control?.set_data && row.doc.item_code) control.set_data(await aliasesOf(row.doc.item_code));
		}, true);
	}

	const picked = async (frm, cdt, cdn) => {
		const row = locals[cdt][cdn];
		const typed = norm(window.vibe_item_typed);
		window.vibe_item_typed = "";
		if (!row.item_code) return;
		const hit = typed && !norm(row.item_code).includes(typed) ? (await aliasesOf(row.item_code)).find((a) => norm(a).includes(typed)) : "";
		if ((hit || "") !== (row.custom_billed_as || "")) frappe.model.set_value(cdt, cdn, "custom_billed_as", hit || "");
	};
	window.vibe_alias_tables = window.vibe_alias_tables || {};
	for (const parent of ["Quotation", "Sales Order", "Delivery Note", "Sales Invoice", "POS Invoice", "Purchase Order", "Purchase Receipt", "Purchase Invoice"]) {
		const dt = `${parent} Item`;
		if (window.vibe_alias_tables[dt]) continue;
		window.vibe_alias_tables[dt] = true;
		frappe.ui.form.on(dt, { item_code: picked });
	}
})();
