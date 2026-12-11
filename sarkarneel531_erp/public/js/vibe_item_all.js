// The item box's list is drawn in full: how many items it holds is set by SHOW_ALL in vibe_parts/item_search.py.
// Loaded after vibe_keys2.js, so this limit is the one that stays.
(() => {
	if (window.vibe_item_all) return;
	window.vibe_item_all = true;
	document.addEventListener("focusin", (e) => {
		const t = e.target;
		const row = t && t.closest && t.closest(".grid-row");
		if (!row || t.getAttribute("data-fieldname") !== "item_code" || !window.cur_frm) return;
		const wrap = row.closest('.frappe-control[data-fieldtype="Table"]');
		const grid = wrap && cur_frm.fields_dict[wrap.getAttribute("data-fieldname")]?.grid;
		const ctl = grid?.grid_rows_by_docname?.[row.getAttribute("data-name")]?.on_grid_fields_dict?.item_code;
		if (ctl && ctl.awesomplete) ctl.awesomplete.maxItems = 20002;
	}, true);
})();
