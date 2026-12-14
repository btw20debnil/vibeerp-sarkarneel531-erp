// "Billed as" (Viberp). Replaces vibe_item_names.js (a new file name because the site caches the old copy).
// Same as before, with one fix: when a line that already holds an item is changed to another, "Billed as" is worked out
// from the NEW item's name, fetched from the server. Before, it read the line's item name while the ERP had not yet
// replaced it, so it still saw the old item's name and left "Billed as" as it was (unless the typed text matched an other name).
// Items are found by name or alias in ERPNext's own item dropdown (vibe_parts/item_search.py).
// "Billed as" is always filled: the alias that was typed, else the item's own name.
(() => {
	const norm = (s) => (s || "").toLowerCase().replace(/[\s\-_./\\,()\[\]{}+&#*:;'"|]+/g, "");
	const names = (text) => (text || "").split(/[\n;]+/).map((s) => s.trim()).filter(Boolean);
	const aliasesOf = async (code) => names((await frappe.db.get_value("Item", code, "custom_aliases")).message?.custom_aliases);
	const nameOf = async (code) => (await frappe.db.get_value("Item", code, "item_name")).message?.item_name;
	const onPosPage = () => /point-of-sale/.test(location.pathname + location.hash);

	// anything left on screen by the old panel's script (a page opened before this change)
	window.vibe_alias_panel_open = false;
	document.getElementById("vibe-alias-panel")?.remove();

	if (!window.vibe_names_listening) {
		window.vibe_names_listening = true;
		window.vibe_pos_alias = window.vibe_pos_alias || {};

		const gridInput = (el) => el && el.closest && el.tagName === "INPUT" && el.closest('.grid-row [data-fieldname="item_code"]');
		// remember what was typed in an item box, so "Billed as" can take the alias it matches
		document.addEventListener("input", (e) => {
			if (gridInput(e.target)) window.vibe_item_typed = e.target.value;
		}, true);

		// Counter: a plain click never adds to a cart line that carries another name.
		const patchPos = () => {
			const pos = window.cur_pos;
			if (!pos || pos.vibe_patched || typeof pos.get_item_from_frm !== "function") return false;
			pos.vibe_patched = true;
			const orig = pos.get_item_from_frm.bind(pos);
			pos.get_item_from_frm = (args) => {
				args = args || {};
				if (args.name) return orig(args);
				const f = window.vibe_pos_force;
				if (f && f.code === args.item_code && Date.now() - f.at < 6000) {
					window.vibe_pos_force = null;
					return {};
				}
				const found = orig(args);
				if (found && found.custom_billed_as) {
					const plain = (pos.frm.doc.items || []).find((i) => i.item_code === args.item_code && !i.custom_billed_as &&
						i.uom === args.uom && (args.batch_no == null || args.batch_no === "null" || i.batch_no === args.batch_no));
					return plain || {};
				}
				return found;
			};
			return true;
		};
		setInterval(() => { if (onPosPage()) patchPos(); }, 500);

		// POS: put the chosen name on the counter's lines (custom_billed_as), kept on the row records themselves.
		window.vibe_pos_rows = window.vibe_pos_rows || {};
		const posDoctype = () => {
			const d = window.cur_pos && cur_pos.frm && cur_pos.frm.doc && cur_pos.frm.doc.doctype;
			if (d) return d;
			const has = (dt) => Object.values((window.locals && locals[`${dt} Item`]) || {}).some((r) => r.item_code);
			return has("POS Invoice") ? "POS Invoice" : "Sales Invoice";
		};
		const posItemDt = () => `${posDoctype()} Item`;
		const posRows = () => Object.values((window.locals && locals[posItemDt()]) || {}).filter((r) => {
			const cd = window.cur_pos && cur_pos.frm && cur_pos.frm.doc;
			return r.item_code && (!cd || !r.parent || r.parent === cd.name);
		});
		const syncPos = () => {
			const rows = posRows();
			if (!rows.length) {
				window.vibe_pos_rows = {};
				for (const c of Object.keys(window.vibe_pos_alias)) if (Date.now() - window.vibe_pos_alias[c].at > 4000) delete window.vibe_pos_alias[c];
				return;
			}
			const live = new Set(rows.map((r) => r.name));
			for (const k of Object.keys(window.vibe_pos_rows)) if (!live.has(k)) delete window.vibe_pos_rows[k];
			for (const code of Object.keys(window.vibe_pos_alias)) {
				const p = window.vibe_pos_alias[code];
				if (Date.now() - p.at > 4000) { delete window.vibe_pos_alias[code]; continue; }
				const target = rows.find((r) => r.item_code === code && !p.known.includes(r.name) && !window.vibe_pos_rows[r.name]);
				if (!target) continue;
				window.vibe_pos_rows[target.name] = { item_code: code, name: p.name };
				delete window.vibe_pos_alias[code];
			}
			for (const row of rows) {
				const b = window.vibe_pos_rows[row.name];
				if (b && b.item_code === row.item_code && row.custom_billed_as !== b.name) row.custom_billed_as = b.name;
			}
		};
		const posMap = () => JSON.stringify(posRows().filter((r) => window.vibe_pos_rows[r.name]).map((r) => ({
			item_code: r.item_code, idx: r.idx, name: window.vibe_pos_rows[r.name].name })));
		const showCart = () => {
			const byName = {};
			for (const r of posRows()) byName[r.name] = r;
			document.querySelectorAll(".point-of-sale-app .cart-item-wrapper").forEach((w) => {
				const row = byName[w.getAttribute("data-row-name")];
				const name = row && row.custom_billed_as;
				let tag = w.querySelector(".vibe-billed-as");
				if (!name) { if (tag) tag.remove(); return; }
				if (!tag) {
					tag = document.createElement("div");
					tag.className = "vibe-billed-as text-muted";
					tag.style.cssText = "font-size:11px;";
					const anchor = w.querySelector(".item-name") || w.firstElementChild;
					if (anchor) anchor.insertAdjacentElement("afterend", tag);
				}
				const txt = `${__("Billed as")}: ${name}`;
				if (tag.textContent !== txt) tag.textContent = txt;
			});
		};
		const syncAll = () => {
			if (!onPosPage()) return;
			syncPos();
			showCart();
			const map = posMap();
			const cur = window.cur_pos && cur_pos.frm && cur_pos.frm.doc;
			if (cur && cur.doctype === posDoctype()) cur.custom_billed_map = map;
			for (const d of Object.values((window.locals && locals[posDoctype()]) || {})) d.custom_billed_map = map;
		};
		setInterval(syncAll, 300);
		window.vibe_pos_sync = syncAll;
		if (frappe.ui && frappe.ui.form && frappe.ui.form.on) {
			for (const dt of ["POS Invoice", "Sales Invoice"]) {
				frappe.ui.form.on(dt, { before_save: () => syncAll(), validate: () => syncAll() });
			}
		}

		// the names offered in "Billed as": the item's own name first, then its other names
		document.addEventListener("focusin", async (e) => {
			const cell = e.target.closest?.('[data-fieldname="custom_billed_as"]');
			const name = cell?.closest(".grid-row")?.getAttribute("data-name");
			if (!name || !window.cur_frm?.fields_dict?.items) return;
			const row = cur_frm.fields_dict.items.grid.grid_rows_by_docname[name];
			const control = row?.on_grid_fields_dict?.custom_billed_as || row?.grid_form?.fields_dict?.custom_billed_as;
			if (!control?.set_data || !row.doc.item_code) return;
			const list = [row.doc.item_name || row.doc.item_code, ...(await aliasesOf(row.doc.item_code))];
			if (row.doc.custom_billed_as) list.push(row.doc.custom_billed_as);
			control.set_data([...new Set(list.filter(Boolean))]);
		}, true);
	}

	// Item picked on a line in any way: fill "Billed as" with the alias the typed text matches, else the item's own name.
	window.vibe_billed_done = window.vibe_billed_done || {};
	const done = window.vibe_billed_done;
	const picked = async (frm, cdt, cdn) => {
		if (onPosPage()) return;
		const row = locals[cdt] && locals[cdt][cdn];
		if (!row) return;
		if (!row.item_code) {
			delete done[cdn];
			if (row.custom_billed_as) frappe.model.set_value(cdt, cdn, "custom_billed_as", "");
			return;
		}
		if (done[cdn] === row.item_code && row.custom_billed_as) return;
		const code = row.item_code;
		done[cdn] = code;
		const typed = norm(window.vibe_item_typed);
		window.vibe_item_typed = "";
		// the line's own item name is still the previous item's until the ERP's answer arrives: ask for the new one
		const itemName = (await nameOf(code)) || row.item_name || code;
		if (row.item_code !== code) return; // the line moved on to another item meanwhile
		const hit = typed && !norm(code).includes(typed) && !norm(itemName).includes(typed)
			? (await aliasesOf(code)).find((a) => norm(a).includes(typed)) : "";
		if (row.item_code !== code) return;
		const want = hit || itemName;
		if (want !== (row.custom_billed_as || "")) frappe.model.set_value(cdt, cdn, "custom_billed_as", want);
	};
	const fillEmpty = (cdt, cdn) => {
		if (onPosPage()) return;
		const row = locals[cdt] && locals[cdt][cdn];
		if (row && row.item_code && !row.custom_billed_as) {
			done[cdn] = row.item_code;
			frappe.model.set_value(cdt, cdn, "custom_billed_as", row.item_name || row.item_code);
		}
	};
	const docOf = (args) => args.find((a) => a && typeof a === "object" && a.doctype && a.name);

	const PARENTS = ["Quotation", "Sales Order", "Delivery Note", "Sales Invoice", "POS Invoice", "Purchase Order", "Purchase Receipt", "Purchase Invoice"];
	window.vibe_names_model = window.vibe_names_model || {};
	for (const parent of PARENTS) {
		const dt = `${parent} Item`;
		const have = (frappe.ui?.form?.handlers?.[dt]?.item_code || []).some((f) => f && f.vibe_billed);
		if (!have && frappe.ui?.form?.on) {
			const h = (frm, cdt, cdn) => picked(frm, cdt, cdn);
			h.vibe_billed = true;
			frappe.ui.form.on(dt, { item_code: h });
		}
		if (!window.vibe_names_model[dt] && frappe.model?.on) {
			window.vibe_names_model[dt] = true;
			frappe.model.on(dt, "item_code", (...args) => {
				const d = docOf(args);
				if (d) setTimeout(() => picked(null, d.doctype, d.name), 0);
			});
			frappe.model.on(dt, "item_name", (...args) => {
				const d = docOf(args);
				if (d) setTimeout(() => fillEmpty(d.doctype, d.name), 50);
			});
		}
	}
})();
