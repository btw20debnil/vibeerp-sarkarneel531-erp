// Alias side panel + "Billed as" (Viberp). Typing an item name or other name in an item box opens a panel on the right
// with one card per item: its actual name and stock, and its aliases under it, each a selectable row. The part typed is
// shown in bold blue; the best match is picked first. Aliases are shown only here, not in ERPNext's own dropdown.
// "Billed as" is always filled: the name picked in the panel, else the alias that was typed, else the item's own name.
(() => {
	const norm = (s) => (s || "").toLowerCase().replace(/[\s\-_./\\,()\[\]{}+&#*:;'"|]+/g, "");
	const names = (text) => (text || "").split(/[\n;]+/).map((s) => s.trim()).filter(Boolean);
	const aliasesOf = async (code) => names((await frappe.db.get_value("Item", code, "custom_aliases")).message?.custom_aliases);
	const esc = (s) => frappe.utils.escape_html(s == null ? "" : String(s));
	const METHOD = "sarkarneel531_erp.vibe_parts.item_alias.search_item_aliases";
	const onPosPage = () => /point-of-sale/.test(location.pathname + location.hash);

	const STYLE = `
#vibe-alias-panel{position:fixed;right:0;top:56px;bottom:0;width:360px;max-width:92vw;z-index:1090;display:flex;flex-direction:column;
 background:var(--card-bg,#fff);border-left:1px solid var(--border-color,#d1d8dd);box-shadow:-6px 0 18px rgba(0,0,0,.08);font-size:13px;}
#vibe-alias-panel .va-top{padding:10px 12px;border-bottom:1px solid var(--border-color,#e2e6e9);color:var(--text-muted,#6c7680);font-size:12px;}
#vibe-alias-panel .va-top b{color:var(--text-color,#1f272e);}
#vibe-alias-panel .va-body{flex:1;overflow:auto;padding:8px;}
#vibe-alias-panel .va-card{border:1px solid var(--border-color,#e2e6e9);border-radius:8px;margin-bottom:8px;overflow:hidden;}
#vibe-alias-panel .va-row{display:flex;align-items:center;gap:8px;padding:6px 10px;cursor:pointer;border-left:3px solid transparent;}
#vibe-alias-panel .va-item{font-weight:600;background:var(--subtle-fg,#f7f8fa);}
#vibe-alias-panel .va-alias{padding-left:24px;color:var(--text-color,#1f272e);}
#vibe-alias-panel .va-alias.va-off{color:var(--text-muted,#8d99a6);}
#vibe-alias-panel .va-row:hover{background:rgba(36,144,239,.06);}
#vibe-alias-panel .va-row.va-active{background:rgba(36,144,239,.14);border-left-color:#2490ef;}
#vibe-alias-panel .va-name{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;}
#vibe-alias-panel .va-name mark{background:none;color:#1f6fc5;font-weight:700;padding:0;}
#vibe-alias-panel .va-stock{font-size:11px;font-weight:500;padding:1px 8px;border-radius:10px;white-space:nowrap;background:#e4f5e9;color:#16794c;}
#vibe-alias-panel .va-stock.va-zero{background:#fde8e8;color:#c0392b;}
#vibe-alias-panel .va-foot{padding:6px 12px;border-top:1px solid var(--border-color,#e2e6e9);font-size:11px;color:var(--text-muted,#8d99a6);}
#vibe-alias-panel kbd{font-size:10px;padding:0 4px;margin:0 1px;border:1px solid var(--border-color,#d1d8dd);border-radius:3px;
 background:var(--control-bg,#f4f5f6);color:inherit;box-shadow:none;}
`;
	const ensureStyle = () => {
		if (document.getElementById("vibe-alias-style")) return;
		const st = document.createElement("style");
		st.id = "vibe-alias-style";
		st.textContent = STYLE;
		document.head.appendChild(st);
	};
	// the typed words, shown in bold wherever they occur in a name
	const typedWords = (txt) => (txt || "").toLowerCase().split(/[^0-9a-z\u0080-￿]+/).filter(Boolean);
	const highlight = (name, words) => {
		const s = String(name || "");
		const low = s.toLowerCase();
		const on = new Array(s.length).fill(false);
		for (const w of words) {
			let i = low.indexOf(w);
			while (i !== -1) {
				for (let j = i; j < i + w.length; j++) on[j] = true;
				i = low.indexOf(w, i + 1);
			}
		}
		let out = "", open = false;
		for (let i = 0; i < s.length; i++) {
			if (on[i] && !open) { out += "<mark>"; open = true; }
			if (!on[i] && open) { out += "</mark>"; open = false; }
			out += esc(s[i]);
		}
		return open ? out + "</mark>" : out;
	};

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
			rows.forEach((r, i) => r.el.classList.toggle("va-active", i === active));
			rows[active]?.el.scrollIntoView({ block: "nearest" });
		};
		const addRow = (card, it, r) => {
			const el = document.createElement("div");
			el.className = "va-row " + (r.actual ? "va-item" : "va-alias" + (r.match ? "" : " va-off"));
			let html = `<span class="va-name" title="${esc(r.name)}">${highlight(r.name, r.words)}</span>`;
			if (r.actual && it.stock != null) {
				html += `<span class="va-stock${it.stock > 0 ? "" : " va-zero"}">${__("Stock")} ${format_number(it.stock)}</span>`;
			}
			el.innerHTML = html;
			const idx = rows.length;
			el.addEventListener("mousedown", (e) => { e.preventDefault(); e.stopPropagation(); active = idx; choose(); });
			card.appendChild(el);
			rows.push({ el, code: it.item_code, name: r.name, match: r.match || 0 });
		};
		const render = (items, txt) => {
			ensureStyle();
			if (panel) panel.remove();
			const words = typedWords(txt);
			panel = document.createElement("div");
			panel.id = "vibe-alias-panel";
			const top = document.createElement("div");
			top.className = "va-top";
			top.innerHTML = `${items.length === 1 ? __("1 item") : __("{0} items", [items.length])} ${__("for")} <b>${esc(txt)}</b>`;
			const body = document.createElement("div");
			body.className = "va-body";
			const foot = document.createElement("div");
			foot.className = "va-foot";
			foot.innerHTML = `<kbd>↑</kbd><kbd>↓</kbd> ${__("move")} &nbsp;·&nbsp; <kbd>Enter</kbd> ${__("pick")} &nbsp;·&nbsp; <kbd>Esc</kbd> ${__("close")}`;
			panel.append(top, body, foot);
			rows = [];
			for (const it of items) {
				const card = document.createElement("div");
				card.className = "va-card";
				addRow(card, it, { name: it.item_name, actual: 1, match: it.name_match, words });
				const aliases = [...(it.aliases || [])].sort((a, b) => b.match - a.match);
				for (const a of aliases) addRow(card, it, { name: a.name, actual: 0, match: a.match, words });
				body.appendChild(card);
			}
			document.body.appendChild(panel);
			window.vibe_alias_panel_open = true;
			// the best match is picked first (the first one when several fit equally)
			active = rows.reduce((best, r, i) => (r.match > rows[best].match ? i : best), 0);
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
					render(items, txt);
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
		const onPos = onPosPage;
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

		// the names offered in "Billed as": the item's own name first, then its other names. The own name is always in the
		// list, so the box never throws away the item name as "not one of the options".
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

	// Item picked on a line in any way (side panel, ERPNext's dropdown, typed and Enter, pasted): fill "Billed as" with
	// the panel's choice, else the alias the typed text matches, else the item's own name. It is never left empty.
	// done[row] remembers the item a line was last named for, so a second trigger for the same pick changes nothing.
	window.vibe_billed_done = window.vibe_billed_done || {};
	const done = window.vibe_billed_done;
	const picked = async (frm, cdt, cdn) => {
		// the counter screen keeps its own names (see the POS patch above); this must not clear them
		if (onPosPage()) return;
		const row = locals[cdt] && locals[cdt][cdn];
		if (!row) return;
		const choice = window.vibe_alias_choice;
		if (choice && choice.dname === cdn && choice.code === row.item_code) {
			window.vibe_alias_choice = null;
			window.vibe_item_typed = "";
			done[cdn] = row.item_code;
			if ((row.custom_billed_as || "") !== choice.name) frappe.model.set_value(cdt, cdn, "custom_billed_as", choice.name);
			return;
		}
		if (!row.item_code) {
			delete done[cdn];
			if (row.custom_billed_as) frappe.model.set_value(cdt, cdn, "custom_billed_as", "");
			return;
		}
		if (done[cdn] === row.item_code && row.custom_billed_as) return;
		done[cdn] = row.item_code;
		const typed = norm(window.vibe_item_typed);
		window.vibe_item_typed = "";
		const hit = typed && !norm(row.item_code).includes(typed) ? (await aliasesOf(row.item_code)).find((a) => norm(a).includes(typed)) : "";
		const want = hit || row.item_name || row.item_code;
		if (want !== (row.custom_billed_as || "")) frappe.model.set_value(cdt, cdn, "custom_billed_as", want);
	};
	// still empty after ERPNext filled in the item's details: put the item's own name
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
	window.vibe_alias_tables = window.vibe_alias_tables || {};
	window.vibe_alias_model = window.vibe_alias_model || {};
	for (const parent of PARENTS) {
		const dt = `${parent} Item`;
		// the form trigger, added again whenever this form's handlers do not have it any more
		const have = (frappe.ui?.form?.handlers?.[dt]?.item_code || []).some((f) => f && f.vibe_billed);
		if (!have && frappe.ui?.form?.on) {
			const h = (frm, cdt, cdn) => picked(frm, cdt, cdn);
			h.vibe_billed = true;
			frappe.ui.form.on(dt, { item_code: h });
		}
		// and a model trigger, which fires on every change of the value however it was made
		if (!window.vibe_alias_model[dt] && frappe.model?.on) {
			window.vibe_alias_model[dt] = true;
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
