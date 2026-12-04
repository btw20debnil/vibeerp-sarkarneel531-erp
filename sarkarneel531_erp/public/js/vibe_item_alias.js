// Alias side panel + "Billed as" (Viberp). Typing an item name or other name in an item box opens a panel on the right
// with the item's actual name and each alias as selectable rows. Falls back to ERPNext's own search if nothing matches.
(() => {
	const norm = (s) => (s || "").toLowerCase().replace(/[\s\-_./\\,()\[\]{}+&#*:;'"|]+/g, "");
	const names = (text) => (text || "").split(/[\n;]+/).map((s) => s.trim()).filter(Boolean);
	const aliasesOf = async (code) => names((await frappe.db.get_value("Item", code, "custom_aliases")).message?.custom_aliases);
	const esc = (s) => frappe.utils.escape_html(s == null ? "" : String(s));
	const METHOD = "sarkarneel531_erp.vibe_parts.item_alias.search_item_aliases";

	if (!window.vibe_alias_listening) {
		window.vibe_alias_listening = true;
		window.vibe_pos_alias = {};
		let panel = null, rows = [], active = 0, timer = null, token = 0, input = null;

		const posInput = (el) => el && el.matches && el.matches(".point-of-sale-app .search-field input, .point-of-sale-app .item-selector input");
		const gridInput = (el) => el && el.closest && el.tagName === "INPUT" && el.closest('.grid-row [data-fieldname="item_code"]');
		const isTarget = (el) => !!(gridInput(el) || posInput(el));

		const close = () => {
			token++;
			window.vibe_alias_panel_open = false;
			if (panel) panel.remove();
			panel = null; rows = []; active = 0;
		};
		const mark = () => {
			rows.forEach((r, i) => { r.el.style.outline = i === active ? "2px solid #2490ef" : ""; });
			rows[active]?.el.scrollIntoView({ block: "nearest" });
		};
		const render = (items) => {
			if (panel) panel.remove();
			panel = document.createElement("div");
			panel.id = "vibe-alias-panel";
			panel.style.cssText = "position:fixed;right:0;top:56px;bottom:0;width:340px;max-width:90vw;overflow:auto;z-index:1090;background:#fff;" +
				"border-left:1px solid #d1d8dd;box-shadow:-2px 0 8px rgba(0,0,0,.15);padding:6px;font-size:13px;";
			rows = [];
			for (const it of items) {
				const head = document.createElement("div");
				head.style.cssText = "background:#f3f3f3;padding:4px 6px;margin-top:6px;font-weight:600;display:flex;justify-content:space-between;";
				head.innerHTML = `<span>${esc(it.item_code)}</span>` + (it.stock != null ? `<span class="text-muted">${__("Stock")}: ${format_number(it.stock)}</span>` : "");
				panel.appendChild(head);
				const list = [{ name: it.item_name, actual: 1, match: it.name_match }, ...it.aliases.map((a) => ({ name: a.name, actual: 0, match: a.match }))];
				list.sort((a, b) => (b.match - a.match) || (b.actual - a.actual));
				for (const r of list) {
					const el = document.createElement("div");
					el.style.cssText = "padding:4px 6px 4px 14px;cursor:pointer;" + (r.match ? "background:#fff3b0;" : "");
					el.innerHTML = esc(r.name) + (r.actual ? ` <span class="text-muted">(${__("actual name")})</span>` : "");
					const idx = rows.length;
					el.addEventListener("mousedown", (e) => { e.preventDefault(); e.stopPropagation(); active = idx; choose(); });
					panel.appendChild(el);
					rows.push({ el, code: it.item_code, name: r.name });
				}
			}
			document.body.appendChild(panel);
			window.vibe_alias_panel_open = true;
			active = 0;
			mark();
		};

		const focusQty = (name, tries = 0) => {
			const cell = document.querySelector(`.grid-row[data-name="${name}"] [data-fieldname="qty"] input`);
			if (cell && cell.offsetParent !== null) { cell.focus(); cell.select && cell.select(); return; }
			const row = window.cur_frm && Object.values(cur_frm.fields_dict).find((f) => f.grid && f.grid.grid_rows_by_docname?.[name])?.grid.grid_rows_by_docname[name];
			if (row && tries === 2) row.activate && row.activate();
			if (tries < 8) setTimeout(() => focusQty(name, tries + 1), 150);
		};

		const choose = () => {
			const pick = rows[active];
			const el = input;
			close();
			if (!pick || !el) return;
			const ac = el.closest(".awesomplete")?.querySelector("ul");
			if (ac) ac.setAttribute("hidden", "");
			if (posInput(el)) return posPick(el, pick);
			const rowEl = el.closest(".grid-row");
			const dname = rowEl?.getAttribute("data-name");
			const field = Object.values(cur_frm?.fields_dict || {}).find((f) => f.grid && f.grid.grid_rows_by_docname?.[dname]);
			if (!field) return;
			const gr = field.grid.grid_rows_by_docname[dname];
			const cdt = field.grid.doctype;
			const hasBilled = frappe.meta.has_field(cdt, "custom_billed_as");
			window.vibe_alias_choice = { code: pick.code, name: pick.name, dname };
			const ctl = gr.on_grid_fields_dict?.item_code;
			const done = () => {
				if (hasBilled) frappe.model.set_value(cdt, dname, "custom_billed_as", pick.name);
				setTimeout(() => focusQty(dname), 350);
			};
			if (locals[cdt][dname].item_code === pick.code) {
				if (ctl) ctl.set_input?.(pick.code);
				done();
			} else if (ctl) {
				Promise.resolve(ctl.set_value(pick.code)).then(() => setTimeout(done, 300));
			} else {
				Promise.resolve(frappe.model.set_value(cdt, dname, "item_code", pick.code)).then(() => setTimeout(done, 300));
			}
		};

		// Counter: an alias pick is always a NEW cart line; a plain click never adds to a line that carries a name.
		// Patches the running counter instance (window.cur_pos) only.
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
		setInterval(() => { if (onPos()) patchPos(); }, 500);

		const posPick = (el, pick) => {
			window.vibe_pos_force = { code: pick.code, at: Date.now() };
			window.vibe_pos_alias[pick.code] = {
				name: pick.name, at: Date.now(),
				known: Object.values((window.locals && locals[posItemDt()]) || {}).map((r) => r.name),
			};
			el.value = pick.code;
			el.dispatchEvent(new Event("input", { bubbles: true }));
			el.dispatchEvent(new KeyboardEvent("keyup", { bubbles: true, key: "e" }));
			let n = 0;
			const t = setInterval(() => {
				const card = Array.from(document.querySelectorAll(".point-of-sale-app .item-wrapper")).find((c) => c.getAttribute("data-item-code") === pick.code);
				if (card) { clearInterval(t); card.click(); el.value = ""; el.dispatchEvent(new Event("input", { bubbles: true })); return; }
				if (++n > 20) clearInterval(t);
			}, 150);
		};

		const search = (el) => {
			const txt = el.value || "";
			const mine = ++token;
			if (norm(txt).length < 2) return close();
			const args = { txt };
			frappe.call({
				method: METHOD, args, type: "GET",
				callback: (r) => {
					if (mine !== token || document.activeElement !== el) return;
					const items = r.message || [];
					if (!items.length) return close();
					input = el;
					render(items);
				},
				error: () => { if (mine === token) close(); },
			});
		};

		document.addEventListener("input", (e) => {
			if (!isTarget(e.target)) return;
			if (gridInput(e.target)) window.vibe_item_typed = e.target.value;
			clearTimeout(timer);
			const el = e.target;
			timer = setTimeout(() => search(el), 250);
		}, true);

		document.addEventListener("keydown", (e) => {
			if (!panel || !rows.length) return;
			const k = e.key;
			if (!["ArrowDown", "ArrowUp", "Enter", "Escape"].includes(k)) return;
			if (e.target !== input) return;
			e.preventDefault();
			e.stopPropagation();
			e.stopImmediatePropagation();
			if (k === "Escape") close();
			else if (k === "Enter") choose();
			else { active = (active + (k === "ArrowDown" ? 1 : rows.length - 1)) % rows.length; mark(); }
		}, true);

		document.addEventListener("focusout", (e) => { if (e.target === input) setTimeout(() => { if (document.activeElement !== input) close(); }, 200); }, true);

		// POS: put the chosen name on the POS Invoice lines (field custom_billed_as on POS Invoice Item)
		// Works on the row records themselves (locals), not on a particular frm object, so re-created rows are covered too.
		// vibe_pos_alias: item_code -> name just picked, waiting for its cart row. vibe_pos_rows: row name -> {item_code, name}.
		window.vibe_pos_rows = {};
		// The doctype the counter really saves: Sales Invoice (is_pos) in v16, POS Invoice with the older flow.
		const posDoctype = () => {
			const d = window.cur_pos && cur_pos.frm && cur_pos.frm.doc && cur_pos.frm.doc.doctype;
			if (d) return d;
			const has = (dt) => Object.values((window.locals && locals[`${dt} Item`]) || {}).some((r) => r.item_code);
			return has("POS Invoice") ? "POS Invoice" : "Sales Invoice";
		};
		const posItemDt = () => `${posDoctype()} Item`;
		const onPos = () => /point-of-sale/.test(location.pathname + location.hash);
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
				if (Date.now() - p.at > 4000) {
					// no new row appeared: ERPNext added the quantity to the row already in the cart
					if (rows.some((r) => r.item_code === code && p.known.includes(r.name))) {
						frappe.show_alert({ message: __("{0} is already in the cart; quantity was added to that line (name kept: {1}). Remove the line to bill it under another name.",
							[code, (window.vibe_pos_rows[(rows.find((r) => r.item_code === code) || {}).name] || {}).name || __("actual name")]), indicator: "orange" }, 8);
					}
					delete window.vibe_pos_alias[code];
					continue;
				}
				// only a row that appeared after the pick, and has no name yet, gets the chosen name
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
		// Transport field custom_billed_map (JSON) on the POS Invoice doc; the server hook fills what is still empty.
		const posMap = () => JSON.stringify(posRows().filter((r) => window.vibe_pos_rows[r.name]).map((r) => ({
			item_code: r.item_code, idx: r.idx, name: window.vibe_pos_rows[r.name].name })));
		// Show the chosen name under the item in the cart.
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
			if (!onPos()) return;
			syncPos();
			showCart();
			const map = posMap();
			const cur = window.cur_pos && cur_pos.frm && cur_pos.frm.doc;
			if (cur && cur.doctype === posDoctype()) cur.custom_billed_map = map;
			for (const d of Object.values((window.locals && locals[posDoctype()]) || {})) d.custom_billed_map = map;
		};
		setInterval(syncAll, 300);
		window.vibe_pos_sync = syncAll;
		// also on the POS Invoice form events, so the values are on the doc right before save
		if (frappe.ui && frappe.ui.form && frappe.ui.form.on) {
			for (const dt of ["POS Invoice", "Sales Invoice"]) {
				frappe.ui.form.on(dt, { before_save: () => syncAll(), validate: () => syncAll() });
			}
		}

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
		// the counter screen keeps its own names (see the POS patch above); this must not clear them
		if (/point-of-sale/.test(location.pathname + location.hash)) return;
		const row = locals[cdt][cdn];
		const choice = window.vibe_alias_choice;
		if (choice && choice.dname === cdn && choice.code === row.item_code) {
			window.vibe_alias_choice = null;
			window.vibe_item_typed = "";
			if ((row.custom_billed_as || "") !== choice.name) frappe.model.set_value(cdt, cdn, "custom_billed_as", choice.name);
			return;
		}
		const typed = norm(window.vibe_item_typed);
		window.vibe_item_typed = "";
		if (!row.item_code) return;
		const hit = typed && !norm(row.item_code).includes(typed) ? (await aliasesOf(row.item_code)).find((a) => norm(a).includes(typed)) : "";
		if ((hit || "") !== (row.custom_billed_as || "")) frappe.model.set_value(cdt, cdn, "custom_billed_as", hit || "");
	};
	window.vibe_alias_tables = window.vibe_alias_tables || {};
	if (frappe.ui && frappe.ui.form && frappe.ui.form.on) {
		for (const parent of ["Quotation", "Sales Order", "Delivery Note", "Sales Invoice", "POS Invoice", "Purchase Order", "Purchase Receipt", "Purchase Invoice"]) {
			const dt = `${parent} Item`;
			if (window.vibe_alias_tables[dt]) continue;
			window.vibe_alias_tables[dt] = true;
			frappe.ui.form.on(dt, { item_code: picked });
		}
	}
})();
