// RG Spare: in an item box on bills and orders, each other name (alias) that matches what was typed is listed as its
// own line, like a main name, with the item it belongs to underneath. Picking it enters that item and puts the name
// typed that way in "Billed as". The empty box (all items) lists main names only.
(() => {
	if (window.vibe_alias_lines) return;
	window.vibe_alias_lines = true;

	const norm = (s) => (s || "").toLowerCase().replace(/[^0-9a-z\u0080-￿]+/g, "");

	function pick(ctl, row, code, alias) {
		const grid_row = row();
		if (!grid_row) return;
		const { doctype: cdt, name: cdn } = grid_row.doc;
		ctl.awesomplete.close();
		// after the box has cleared the picked line's own text
		setTimeout(async () => {
			if (frappe.meta.has_field(cdt, "custom_billed_as")) {
				// tell "Billed as" this line is already named, so it is not replaced by the main name
				window.vibe_billed_done = window.vibe_billed_done || {};
				window.vibe_billed_done[cdn] = code;
				window.vibe_item_typed = "";
				await frappe.model.set_value(cdt, cdn, "custom_billed_as", alias);
			}
			await frappe.model.set_value(cdt, cdn, "item_code", code);
			// the line already held this item: the model did not change, so show it in the box again
			ctl.refresh && ctl.refresh();
		}, 80);
	}

	function withAliases(list, found, q, ctl, row) {
		const byCode = {};
		for (const f of found) byCode[f.item_code] = f;
		const out = [];
		for (const line of list) {
			const f = line && !line.action && byCode[line.value];
			const hits = f ? f.aliases.filter((a) => norm(a.name).includes(q)) : [];
			if (!hits.length) {
				out.push(line);
				continue;
			}
			// keep the main line only when the main name itself matches what was typed
			if (norm(line.value).includes(q) || norm(f.item_name).includes(q)) out.push(line);
			for (const a of hits) {
				out.push({
					value: `${line.value}::${a.name}__link_option`,
					label: a.name,
					description: __("Other name of {0}", [line.value]),
					vibe_alias: true,
					action: () => pick(ctl, row, line.value, a.name),
				});
			}
		}
		return out;
	}

	// The list's own "list" setter: the ERP's dropdown is a subclass, so it sits further up the chain.
	function listSetter(obj) {
		for (let p = Object.getPrototypeOf(obj); p; p = Object.getPrototypeOf(p)) {
			const d = Object.getOwnPropertyDescriptor(p, "list");
			if (d) return d.set;
		}
		return null;
	}

	// The other-name lines arrive a moment after the main ones: keep the arrow-key highlight on the same item.
	function keepHighlight(aw, redraw) {
		const at = aw.index > 0 && aw.suggestions && aw.suggestions[aw.index];
		const value = at ? String(at.value) : "";
		redraw();
		if (!value) return;
		const all = aw.suggestions || [];
		let i = all.findIndex((s) => String(s.value) === value);
		if (i < 0) i = all.findIndex((s) => String(s.value).startsWith(`${value}::`));
		if (i >= 0) aw.goto(i);
	}

	function watch(ctl, input, row) {
		const aw = ctl.awesomplete;
		if (!aw || aw.vibe_alias_watched) return;
		const set_list = listSetter(aw);
		if (!set_list) return;
		aw.vibe_alias_watched = true;
		let latest = 0;
		Object.defineProperty(aw, "list", {
			configurable: true,
			set(list) {
				set_list.call(aw, list);
				const run = ++latest;
				const typed = input.value;
				const q = norm(typed);
				if (q.length < 2 || !Array.isArray(list) || list.some((l) => l && l.vibe_alias)) return;
				frappe.call({
					method: "sarkarneel531_erp.vibe_parts.alias_lines.all_matches",
					args: { txt: typed },
				}).then((r) => {
					if (run !== latest || input.value !== typed || document.activeElement !== input) return;
					const out = withAliases(list, r.message || [], q, ctl, row);
					if (out.some((l) => l && l.vibe_alias)) keepHighlight(aw, () => set_list.call(aw, out));
				});
			},
		});
	}

	function attach(e) {
		const t = e.target;
		const el = t && t.closest && t.closest(".grid-row");
		if (!el || t.getAttribute("data-fieldname") !== "item_code" || !window.cur_frm) return;
		const wrap = el.closest('.frappe-control[data-fieldtype="Table"]');
		const grid = wrap && cur_frm.fields_dict[wrap.getAttribute("data-fieldname")]?.grid;
		const row = () => grid?.grid_rows_by_docname?.[el.getAttribute("data-name")];
		const ctl = row()?.on_grid_fields_dict?.item_code;
		if (ctl) watch(ctl, t, row);
	}
	document.addEventListener("focusin", attach, true);
	document.addEventListener("input", attach, true);
})();
