// "Sales history" switch on Sales Order and Sales Invoice. When it is on and the cursor is on an item line, two
// windows on the right show what that item was sold for before: to this customer (top) and to other customers (bottom).
// Off by default; it stays as set from bill to bill until the page is loaded again.
// The numbers are asked for ahead (whole bill at once, and the item highlighted in the search list), so moving to another
// line only reads memory and draws at once.
(() => {
	if (window.vibe_item_history) return;
	window.vibe_item_history = true;
	const FORMS = ["Sales Order", "Sales Invoice"];
	const URL = "/api/method/sarkarneel531_erp.vibe_parts.item_history.history";
	const CHUNK = 50; // the server takes at most this many items in one call
	const narrow = window.matchMedia("(max-width: 1279px)"); // no room beside the table: the panel goes under it

	const css = document.createElement("style");
	css.textContent = `
		.vibe-hist-switch { position: absolute; top: -4px; right: 0; z-index: 1; display: inline-flex; align-items: center; gap: 7px;
			padding: 3px 0 3px 6px; border: 0; background: none; font-size: 13px; color: var(--text-muted); cursor: pointer; }
		.vibe-hist-switch i { width: 28px; height: 16px; border-radius: 8px; background: var(--gray-400, #b8bec6); position: relative; transition: background .12s; }
		.vibe-hist-switch i::after { content: ""; position: absolute; top: 2px; left: 2px; width: 12px; height: 12px; border-radius: 50%;
			background: #fff; transition: left .12s; }
		.vibe-hist-switch[aria-checked="true"] { color: var(--text-color); }
		.vibe-hist-switch[aria-checked="true"] i { background: #3a6ea5; }
		.vibe-hist-switch[aria-checked="true"] i::after { left: 14px; }
		.vibe-hist-pane { position: relative; padding-right: 340px; }
		/* the narrower table: "Billed as" and Description give way, so Rate and Amount stay whole */
		.vibe-hist-pane [data-fieldname="items"] .data-row > :is([data-fieldname="custom_billed_as"], [data-fieldname="custom_line_description"]) { flex: 1 1 70px !important; width: 70px !important; min-width: 0; }
		.vibe-hist-pane [data-fieldname="items"] .data-row > [data-fieldname="qty"] { flex: 1 1 64px !important; width: 64px !important; }
		.vibe-hist-pane [data-fieldname="items"] .data-row > :is([data-fieldname="rate"], [data-fieldname="amount"]) { flex: 1 1 112px !important; width: 112px !important; }
		.vibe-hist-col { position: absolute; top: 0; right: 0; bottom: 0; width: 340px; padding: 12px 12px 12px 0; pointer-events: none; }
		.vibe-hist-box { position: sticky; top: 102px; height: calc(100vh - 118px); min-height: 320px; display: flex; flex-direction: column; gap: 14px;
			outline: none; pointer-events: auto; color: var(--text-color); font-size: 12px; line-height: 1.35; }
		.vibe-hist-box[hidden] { display: none; }
		/* one window each, half the height, always the same size, so nothing moves from line to line */
		.vibe-hist-win { flex: 1 1 0; min-height: 0; display: flex; flex-direction: column; overflow: hidden;
			border: 1px solid #3a6ea5; border-radius: 8px; background: var(--fg-color, var(--card-bg)); }
		.vibe-hist-title { flex: none; padding: 6px 10px; background: #3a6ea5; color: #fff; font-weight: 600; }
		.vibe-hist-title div { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
		.vibe-hist-title small { display: block; font-size: 11.5px; font-weight: 400; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
		.vibe-hist-body { flex: 1 1 0; min-height: 0; overflow-y: auto; }
		@media (min-width: 1480px) {
			.vibe-hist-pane { padding-right: 396px; }
			.vibe-hist-col { width: 396px; padding-right: 16px; }
		}
		.vibe-hist-col.under { position: static; width: auto; height: 270px; padding: 10px 0 0; }
		.vibe-hist-col.under .vibe-hist-box { position: static; height: 260px; min-height: 0; flex-direction: row; }
		.vibe-hist-box table { width: 100%; border-collapse: separate; border-spacing: 0; font-variant-numeric: tabular-nums; }
		.vibe-hist-box :is(th, td) { padding: 5px 5px; vertical-align: top; text-align: left; border-bottom: 1px solid var(--border-color); border-right: 1px solid var(--border-color); }
		.vibe-hist-box :is(th, td):last-child { border-right: 0; }
		.vibe-hist-box th { position: sticky; top: 0; font-weight: 600; white-space: nowrap; color: var(--text-color); background: var(--subtle-fg, var(--control-bg)); }
		.vibe-hist-box tbody tr:nth-child(even) td { background: var(--subtle-accent, transparent); }
		.vibe-hist-box :is(th, td).n { text-align: right; white-space: nowrap; }
		.vibe-hist-box .d { white-space: nowrap; width: 1%; }
		.vibe-hist-box .c { overflow-wrap: anywhere; }
		.vibe-hist-box td.r { font-weight: 600; }
		.vibe-hist-quiet { color: var(--text-muted); padding: 10px; }
	`;
	document.head.appendChild(css);

	let on = false;
	let cache = {}; // company|customer|item: { state: "loading" | "ready" | "failed", mine, others }
	let round = 0; // goes up when the cache is cleared, so an answer asked for before that is dropped
	let openDoc = ""; // the document the cache belongs to
	let lastRow = null; // the line the cursor was on last
	let clicked = null; // a submitted bill has no boxes to put the cursor in: the line clicked instead

	const esc = (t) => frappe.utils.escape_html(String(t == null ? "" : t));
	const form = () => (window.cur_frm && FORMS.includes(cur_frm.doctype) && cur_frm.fields_dict.items ? cur_frm : null);
	const locked = (frm) => frm.doc.docstatus !== 0;
	const keyOf = (frm, item) => [frm.doc.company, frm.doc.customer, item].join("|");
	const forget = () => { cache = {}; round++; };

	// ---- asking the server ----
	// plain fetch: frappe.call shows pop-ups of its own when a call fails, even a silent one
	const ask = (frm, items) => {
		const { company, customer, name } = frm.doc;
		const mark = round, mine = cache;
		const keys = items.map((i) => keyOf(frm, i));
		keys.forEach((k) => { mine[k] = { state: "loading" }; });
		const stop = new AbortController();
		const timer = setTimeout(() => stop.abort(), 20000);
		fetch(URL, {
			method: "POST",
			signal: stop.signal,
			headers: { "X-Frappe-CSRF-Token": frappe.csrf_token, Accept: "application/json" },
			body: new URLSearchParams({ company: company || "", customer, items: JSON.stringify(items), exclude: name || "" }),
		}).then((r) => (r.ok ? r.json() : Promise.reject(r.status))).then((r) => r.message || {}).catch(() => ({})).then((got) => {
			clearTimeout(timer);
			if (mark !== round) return;
			items.forEach((item, i) => {
				const h = got[item];
				mine[keys[i]] = h ? { state: "ready", mine: table(h.mine, company), others: table(h.others, company, true) } : { state: "failed" };
			});
			draw();
		});
	};
	// asks only for what is not here yet and not on its way
	const need = (frm, items, retry) => {
		if (!on || !frm.doc.customer) return;
		const want = [...new Set(items)].filter((i) => {
			const c = i && cache[keyOf(frm, i)];
			return i && (!c || (retry && c.state === "failed"));
		});
		for (let i = 0; i < want.length; i += CHUNK) ask(frm, want.slice(i, i + CHUNK));
	};
	const needAll = (frm, retry) => need(frm, (frm.doc.items || []).map((r) => r.item_code), retry);

	// ---- drawing ----
	const table = (rows, company, others) => {
		if (!rows || !rows.length) return `<div class="vibe-hist-quiet">${__("Not sold before")}</div>`;
		const currency = (frappe.get_doc(":Company", company) || {}).default_currency || frappe.boot.sysdefaults.currency;
		// one unit for all: it goes in the heading; mixed units: beside each quantity, as the rates are not alike
		const uoms = [...new Set(rows.map((r) => r.uom || ""))];
		const head = uoms.length === 1 && uoms[0] ? ` (${esc(uoms[0])})` : "";
		const line = (r) => {
			const qty = format_number(r.qty, null, flt(r.qty) % 1 ? 2 : 0) + (uoms.length > 1 && r.uom ? ` ${r.uom}` : "");
			const date = esc(frappe.datetime.str_to_user(r.date));
			return `<tr title="${esc(r.name)}"><td class="d">${date}</td>${others ? `<td class="c">${esc(r.customer)}</td>` : ""}
				<td class="n">${esc(qty)}</td><td class="n r">${esc(format_currency(r.rate, currency))}</td>${others ? "" : `<td class="n">${esc(format_currency(flt(r.qty) * flt(r.rate), currency))}</td>`}</tr>`;
		};
		return `<table><thead><tr><th>${__("Date")}</th>${others ? `<th>${__("Customer")}</th>` : ""}
			<th class="n">${__("Qty")}${head}</th><th class="n">${__("Rate")}</th>${others ? "" : `<th class="n">${__("Amount")}</th>`}</tr></thead><tbody>${rows.map(line).join("")}</tbody></table>`;
	};

	// the item line the cursor is on
	const rowOf = (frm, el) => {
		const row = el && el.closest && el.closest(".grid-row[data-name]");
		return row && $(frm.fields_dict.items.wrapper)[0].contains(row) ? row.getAttribute("data-name") : null;
	};
	const currentRow = (frm) => rowOf(frm, document.activeElement) || (locked(frm) ? clicked : null);

	const content = (frm, name) => {
		const row = name && (frm.doc.items || []).find((r) => r.name === name);
		if (!row || !row.item_code) return "";
		// not row.item_name: just after a pick that is still the item before
		const item = esc(frappe.utils.get_link_title("Item", row.item_code) || row.item_code);
		const win = (title, body) => `<div class="vibe-hist-win"><div class="vibe-hist-title"><div>${title}</div><small>${item}</small></div><div class="vibe-hist-body">${body}</div></div>`;
		const quiet = (t) => `<div class="vibe-hist-quiet">${t}</div>`;
		const c = frm.doc.customer && cache[keyOf(frm, row.item_code)];
		let wait = "";
		if (!frm.doc.customer) wait = quiet(__("Pick the customer to see the sales history."));
		else if (!c || c.state === "loading") wait = quiet(__("Loading..."));
		else if (c.state === "failed") wait = quiet(__("Could not load the sales history. It is tried again on the next line."));
		const who = frm.doc.customer ? __("Sold to {0}", [esc(frm.doc.customer_name || frm.doc.customer)]) : __("Sold to this customer");
		return win(who, wait || c.mine) + win(__("Sold to other customers"), wait || c.others);
	};

	const draw = () => {
		const frm = form();
		const ui = frm && frm.vibe_hist;
		if (!ui || !on) return;
		const html = content(frm, currentRow(frm));
		if (html === ui.shown) return;
		ui.shown = html;
		if (html) ui.box.innerHTML = html;
		ui.box.hidden = !html;
	};

	// ---- the switch and the panel's place ----
	const build = (frm) => {
		const field = $(frm.fields_dict.items.wrapper)[0];
		const btn = document.createElement("button");
		btn.type = "button";
		btn.tabIndex = -1; // Tab and Enter go through the boxes as before
		btn.className = "vibe-hist-switch";
		btn.setAttribute("role", "switch");
		btn.innerHTML = `${__("Sales history")}<i></i>`;
		btn.addEventListener("mousedown", (e) => e.preventDefault()); // the cursor stays in its box
		btn.addEventListener("click", () => {
			on = !on;
			layout(frm);
			if (on) needAll(frm, true);
			draw();
		});
		const col = document.createElement("div");
		col.className = "vibe-hist-col";
		const box = document.createElement("div");
		box.className = "vibe-hist-box";
		box.tabIndex = -1;
		box.hidden = true;
		box.addEventListener("mousedown", (e) => e.preventDefault());
		col.appendChild(box);
		frm.vibe_hist = { field, btn, col, box, shown: "" };
	};
	// the room is kept while the switch is on, so the table does not jump as the panel comes and goes
	const layout = (frm) => {
		if (!frm.vibe_hist) build(frm);
		const { field, btn, col, box } = frm.vibe_hist;
		const pane = field.closest(".tab-pane") || field.closest(".form-page");
		const under = narrow.matches;
		if (btn.parentElement !== field) {
			field.style.position = "relative";
			field.appendChild(btn);
		}
		btn.setAttribute("aria-checked", String(on));
		pane.classList.toggle("vibe-hist-pane", on && !under);
		col.classList.toggle("under", under);
		if (!on) {
			col.remove();
			box.hidden = true;
			frm.vibe_hist.shown = "";
		} else if (col.parentElement !== (under ? field : pane)) {
			(under ? field : pane).appendChild(col);
		}
	};
	narrow.addEventListener("change", () => form() && form().vibe_hist && layout(form()));

	// ---- following the cursor ----
	document.addEventListener("focusin", (e) => {
		const frm = on && form();
		if (!frm) return;
		const name = rowOf(frm, e.target);
		if (name || !$(frm.fields_dict.items.wrapper)[0].contains(e.target)) clicked = name;
		if (name && name !== lastRow) needAll(frm, true); // also lines added since, and a failed call once more
		lastRow = name;
		draw();
	}, true);
	// redrawing the table drops the cursor for a moment: hide only if it has not come back
	const check = () => setTimeout(draw, 100);
	document.addEventListener("focusout", () => on && check(), true);
	document.addEventListener("mousedown", (e) => {
		const frm = on && form();
		if (!frm || !locked(frm) || !frm.vibe_hist || frm.vibe_hist.box.contains(e.target) || frm.vibe_hist.btn.contains(e.target)) return;
		const name = rowOf(frm, e.target);
		if (name && name !== clicked) needAll(frm, true);
		clicked = name;
		draw();
	}, true);
	// the item highlighted in the search list: asked for before it is picked
	let soon = null;
	document.addEventListener("awesomplete-highlight", (e) => {
		const frm = on && form();
		if (!frm || e.target.getAttribute("data-fieldname") !== "item_code" || !rowOf(frm, e.target)) return;
		const value = String((e.text && e.text.value) || (e.detail && e.detail.text && e.detail.text.value) || "");
		clearTimeout(soon);
		if (!value || (value.includes("__link_option") && !value.includes("::"))) return; // Create new, Advanced Search
		soon = setTimeout(() => form() === frm && need(frm, [value.split("::")[0]]), 60);
	}, true);

	// ---- the form's own events ----
	const changed = (frm) => { needAll(frm); draw(); };
	const handlers = {
		refresh(frm) {
			const id = `${frm.doctype}|${frm.doc.name}`;
			if (id !== openDoc) {
				forget();
				openDoc = id;
				clicked = lastRow = null;
			}
			layout(frm);
			changed(frm);
		},
		customer: changed,
		customer_name: draw,
		company: changed,
		on_submit: forget, // the refresh that follows asks again
	};
	const lines = {
		item_code(frm, cdt, cdn) {
			need(frm, [locals[cdt][cdn].item_code]);
			draw();
		},
		items_remove: check,
	};
	FORMS.forEach((dt) => {
		frappe.ui.form.on(dt, handlers);
		frappe.ui.form.on(`${dt} Item`, lines);
	});
	// the first save gives the document its number: still the same document
	$(document).on("rename", (e, dt, from, to) => {
		if (openDoc === `${dt}|${from}`) openDoc = `${dt}|${to}`;
	});
	frappe.router && frappe.router.on("change", () => { clicked = null; if (on) check(); });
})();
