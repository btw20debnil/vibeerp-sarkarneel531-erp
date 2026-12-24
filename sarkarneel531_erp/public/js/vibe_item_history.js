// "Sales history" switch on Sales Order and Sales Invoice. When it is on and the cursor is on an item line, three
// windows on the right show the item's last 5 purchases (only for people who may see buying prices), and what it was sold
// for before: the last 5 to this customer, and the last 20 to other customers.
// The line is the one the cursor is on, or the one the mouse is over. Off by default; it stays as set from bill to bill until the page is loaded again.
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
			background: var(--fg-color, #fff); transition: left .12s; }
		.vibe-hist-switch[aria-checked="true"] { color: var(--text-color); }
		.vibe-hist-switch[aria-checked="true"] i { background: var(--text-color); }
		.vibe-hist-switch[aria-checked="true"] i::after { left: 14px; }
		.vibe-hist-pane { position: relative; padding-right: 340px; }
		/* a saved bill has a sidebar there (Assign, Tags...): the windows take its place while the switch is on */
		.vibe-hist-on .layout-side-section { display: none !important; }
		/* the narrower table: "Billed as" and Description give way, so Rate and Amount stay whole */
		.vibe-hist-pane [data-fieldname="items"] .data-row > :is([data-fieldname="custom_billed_as"], [data-fieldname="custom_line_description"]) { flex: 1 1 70px !important; width: 70px !important; min-width: 0; }
		.vibe-hist-pane [data-fieldname="items"] .data-row > [data-fieldname="qty"] { flex: 1 1 64px !important; width: 64px !important; }
		.vibe-hist-pane [data-fieldname="items"] .data-row > :is([data-fieldname="rate"], [data-fieldname="amount"]) { flex: 1 1 112px !important; width: 112px !important; }
		.vibe-hist-col { position: absolute; top: 0; right: 0; bottom: 0; width: 340px; padding: 12px 12px 12px 0; pointer-events: none; }
		.vibe-hist-box { position: sticky; top: 102px; height: calc(100vh - 118px); min-height: 320px; display: flex; flex-direction: column; gap: 6px;
			outline: none; pointer-events: auto; color: var(--text-color); font-size: 12.5px; line-height: 1.3; letter-spacing: 0; }
		.vibe-hist-box[hidden] { display: none; }
		.vibe-hist-item { flex: none; margin-bottom: -1px; font-size: 13px; font-weight: 600; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
		/* always the same size, so nothing moves from line to line: purchases and this customer take
		   just their 5 rows, other customers have the rest and scroll */
		.vibe-hist-win { flex: 0 0 177px; min-height: 0; display: flex; flex-direction: column; overflow: hidden;
			border: 1px solid var(--border-color); border-radius: 10px; background: var(--fg-color, var(--card-bg)); }
		.vibe-hist-win.others { flex: 1 1 0; }
		.vibe-hist-title { flex: none; height: 30px; padding: 0 12px; font-size: 12.5px; font-weight: 600; line-height: 30px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
		.vibe-hist-body { flex: 1 1 0; min-height: 0; overflow-y: auto; scrollbar-width: thin; }
		@media (min-width: 1480px) {
			.vibe-hist-pane { padding-right: 396px; }
			.vibe-hist-col { width: 396px; padding-right: 16px; }
		}
		@media (min-width: 1700px) {
			.vibe-hist-pane { padding-right: 456px; }
			.vibe-hist-col { width: 456px; }
		}
		.vibe-hist-col.under { position: static; width: auto; height: auto; padding: 10px 0 0; }
		.vibe-hist-col.under .vibe-hist-box { position: static; height: auto; min-height: 0; flex-flow: row wrap; }
		.vibe-hist-col.under .vibe-hist-item { flex: 1 0 100%; }
		.vibe-hist-col.under .vibe-hist-win { flex: 1 1 40%; height: 177px; }
		.vibe-hist-col.under .vibe-hist-win.others { flex: 1 0 100%; height: 298px; }
		/* a ledger page: ink rules above and below the headings, hairlines for rows and columns */
		.vibe-hist-box table { width: 100%; table-layout: fixed; border-collapse: separate; border-spacing: 0; font-variant-numeric: tabular-nums; }
		.vibe-hist-box :is(th, td) { height: 24px; padding: 2px 7px; vertical-align: middle; text-align: left; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
			border-bottom: 1px solid var(--border-color); border-left: 1px solid var(--border-color); }
		.vibe-hist-box :is(th, td):first-child { border-left: 0; padding-left: 12px; }
		.vibe-hist-box :is(th, td):last-child { padding-right: 12px; }
		.vibe-hist-box th { position: sticky; top: 0; font-size: 11.5px; font-weight: 500; color: var(--text-muted); background: var(--fg-color, var(--card-bg));
			border-top: 1px solid var(--text-color); border-bottom-color: var(--text-color); }
		.vibe-hist-box :is(th, td).n { text-align: right; }
		.vibe-hist-box .d { width: 80px; }
		.vibe-hist-box .q { width: 62px; }
		.vibe-hist-box .r { width: 84px; }
		@media (max-height: 850px) { /* a low screen: tighter, so 5, 5 and at least 10 rows still show */
			.vibe-hist-col:not(.under) .vibe-hist-win:not(.others) { flex-basis: 162px; }
			.vibe-hist-col:not(.under) .vibe-hist-title { height: 27px; line-height: 27px; }
			.vibe-hist-col:not(.under) :is(th, td) { height: 22px; padding-top: 1px; padding-bottom: 1px; }
		}
		.vibe-hist-box td.d { color: var(--text-muted); }
		.vibe-hist-box td.r { font-weight: 600; }
		.vibe-hist-box .draft td.r { font-weight: 400; } /* a draft's rate is not final yet */
		/* what it cost: the one colour in the panel, so it is never taken for a selling rate */
		.vibe-hist-win.bought td.r { color: #b3261e; }
		[data-theme="dark"] .vibe-hist-win.bought td.r { color: #f28b82; }
		.vibe-hist-quiet { padding: 10px 12px; color: var(--text-muted); border-top: 1px solid var(--text-color); }
	`;
	document.head.appendChild(css);

	let on = false;
	let cache = {}; // company|customer|item: { state: "loading" | "ready" | "failed", bought, mine, others }
	let costs = true; // this login may see buying prices: known from the first answer
	let round = 0; // goes up when the cache is cleared, so an answer asked for before that is dropped
	let openDoc = ""; // the document the cache belongs to
	let lastRow = null; // the line the cursor was on last
	let clicked = null; // a submitted bill has no boxes to put the cursor in: the line clicked instead

	let hover = null; // the line the mouse is over: it goes before the line with the cursor
	let mouse = { x: -1, y: -1 }; // where the mouse was last
	let rest = null; // where the mouse stood when the cursor moved to a line: a nudge from there does not count
	let leaving = null; // timer: the mouse has left the lines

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
			body: new URLSearchParams({ company: company || "", customer: customer || "", items: JSON.stringify(items), exclude: name || "" }),
		}).then((r) => (r.ok ? r.json() : Promise.reject(r.status))).then((r) => r.message || {}).catch(() => ({})).then((got) => {
			clearTimeout(timer);
			if (mark !== round) return;
			items.forEach((item, i) => {
				const h = got[item];
				mine[keys[i]] = h ? {
					state: "ready",
					bought: h.bought && table(h.bought, company, "supplier"), // missing: this login may not see buying prices
					mine: table(h.mine, company), others: table(h.others, company, "customer"),
				} : { state: "failed" };
			});
			draw();
		});
	};
	// asks only for what is not here yet and not on its way
	const need = (frm, items, retry) => {
		if (!on) return;
		const want = [...new Set(items)].filter((i) => {
			const c = i && cache[keyOf(frm, i)];
			return i && (!c || (retry && c.state === "failed"));
		});
		for (let i = 0; i < want.length; i += CHUNK) ask(frm, want.slice(i, i + CHUNK));
	};
	const needAll = (frm, retry) => need(frm, (frm.doc.items || []).map((r) => r.item_code), retry);

	// ---- drawing ----
	const table = (rows, company, party) => {
		if (!rows || !rows.length) return `<div class="vibe-hist-quiet">${party === "supplier" ? __("Not purchased before") : __("Not sold before")}</div>`;
		const currency = (frappe.get_doc(":Company", company) || {}).default_currency || frappe.boot.sysdefaults.currency;
		// the currency and the unit go in the headings, so the columns hold only numbers. Mixed units: beside each quantity
		const sign = esc(get_currency_symbol(currency) || currency);
		const uoms = [...new Set(rows.map((r) => r.uom || ""))];
		const unit = uoms.length === 1 && uoms[0] ? ` ${esc(uoms[0])}` : "";
		const money = (v) => esc(format_number(v, get_number_format(currency), 2));
		const line = (r) => {
			const qty = esc(format_number(r.qty, null, flt(r.qty) % 1 ? 2 : 0) + (uoms.length > 1 && r.uom ? ` ${r.uom}` : ""));
			return `<tr title="${esc(r.name)}${r.draft ? ` (${__("Draft")})` : ""}"${r.draft ? ` class="draft"` : ""}><td class="d">${esc(moment(r.date).format("D MMM YY"))}</td>${party ? `<td class="c" title="${esc(r[party])}">${esc(r[party])}</td>` : ""}
				<td class="n q">${qty}</td><td class="n r">${money(r.rate)}</td>${party ? "" : `<td class="n">${money(flt(r.qty) * flt(r.rate))}</td>`}</tr>`;
		};
		return `<table><thead><tr><th class="d">${__("Date")}</th>${party ? `<th>${party === "supplier" ? __("Supplier") : __("Customer")}</th>` : ""}
			<th class="n q">${__("Qty")}${unit}</th><th class="n r">${__("Rate")} ${sign}</th>${party ? "" : `<th class="n">${__("Amount")} ${sign}</th>`}</tr></thead><tbody>${rows.map(line).join("")}</tbody></table>`;
	};

	// the item line the cursor is on
	const rowOf = (frm, el) => {
		const row = el && el.closest && el.closest(".grid-row[data-name]");
		return row && $(frm.fields_dict.items.wrapper)[0].contains(row) ? row.getAttribute("data-name") : null;
	};
	const currentRow = (frm) => hover || rowOf(frm, document.activeElement) || (locked(frm) ? clicked : null);

	const content = (frm, name) => {
		const row = name && (frm.doc.items || []).find((r) => r.name === name);
		if (!row || !row.item_code) return "";
		// not row.item_name: just after a pick that is still the item before
		const item = esc(frappe.utils.get_link_title("Item", row.item_code) || row.item_code);
		const win = (title, body, kind = "") => `<div class="vibe-hist-win ${kind}"><div class="vibe-hist-title" title="${title}">${title}</div><div class="vibe-hist-body">${body}</div></div>`;
		const quiet = (t) => `<div class="vibe-hist-quiet">${t}</div>`;
		const c = cache[keyOf(frm, row.item_code)];
		let wait = "";
		if (!c || c.state === "loading") wait = quiet(__("Loading..."));
		else if (c.state === "failed") wait = quiet(__("Could not load the history. It is tried again on the next line."));
		else costs = !!c.bought;
		const pick = frm.doc.customer ? "" : quiet(__("Pick the customer to see the sales history."));
		const who = frm.doc.customer ? __("Sold to {0}", [esc(frm.doc.customer_name || frm.doc.customer)]) : __("Sold to this customer");
		return `<div class="vibe-hist-item" title="${item}">${item}</div>` + (costs ? win(__("Purchased from"), wait || c.bought, "bought") : "")
			+ win(who, pick || wait || c.mine, "mine") + win(__("Sold to other customers"), pick || wait || c.others, "others");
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
		$(frm.wrapper)[0].classList.toggle("vibe-hist-on", on);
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
		if (name) { // the cursor moved by key or click: that line shows, wherever the mouse is resting
			hover = null;
			rest = { ...mouse };
		}
		draw();
	}, true);
	// redrawing the table drops the cursor for a moment: hide only if it has not come back
	const check = () => setTimeout(draw, 100);
	let outside = false; // the mouse was pressed outside the lines: the cursor is not coming back, so no wait
	document.addEventListener("focusout", () => on && (outside ? setTimeout(draw) : check()), true);
	document.addEventListener("mousedown", (e) => {
		const at = on && form();
		outside = !!at && !rowOf(at, e.target);
		setTimeout(() => { outside = false; });
	}, true);
	document.addEventListener("mousedown", (e) => {
		const frm = on && form();
		if (!frm || !locked(frm) || !frm.vibe_hist || frm.vibe_hist.box.contains(e.target) || frm.vibe_hist.btn.contains(e.target)) return;
		const name = rowOf(frm, e.target);
		if (name && name !== clicked) needAll(frm, true);
		clicked = name;
		draw();
	}, true);
	// is the mouse on its way to the windows? Then they wait for it; any other way out of the lines hides them at once
	const heading = (from, to, box) => {
		const b = box.getBoundingClientRect();
		const far = (m) => Math.hypot(Math.max(b.left - m.x, 0, m.x - b.right), Math.max(b.top - m.y, 0, m.y - b.bottom));
		return far(from) - far(to) > Math.hypot(to.x - from.x, to.y - from.y) * (narrow.matches ? 0.25 : 0.6); // under the table it is wide: a slant is enough
	};
	const unhover = () => { clearTimeout(leaving); leaving = hover = null; draw(); };
	document.addEventListener("mousemove", (e) => {
		const frm = on && form();
		// the browser also reports a move when the page scrolls under a mouse that stands still
		if (!frm || !frm.vibe_hist || (e.clientX === mouse.x && e.clientY === mouse.y)) return;
		const from = mouse;
		mouse = { x: e.clientX, y: e.clientY };
		if (rest && Math.hypot(mouse.x - rest.x, mouse.y - rest.y) < 10) return;
		rest = null;
		const name = rowOf(frm, e.target);
		if (name || frm.vibe_hist.box.contains(e.target)) {
			clearTimeout(leaving);
			leaving = null;
			if (!name || name === hover) return;
			hover = name;
			needAll(frm, true);
			draw();
		} else if (hover) {
			clearTimeout(leaving);
			if (heading(from, mouse, frm.vibe_hist.box)) leaving = setTimeout(unhover, 300); // stopped on the way
			else unhover();
		}
	}, { capture: true, passive: true });
	document.documentElement.addEventListener("mouseleave", () => hover && unhover());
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
				clicked = lastRow = hover = null;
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
	frappe.router && frappe.router.on("change", () => { clicked = hover = null; if (on) check(); });
})();
