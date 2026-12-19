// A quantity or rate typed on a line stays as typed. ERPNext looks the item up when it is picked, and its answer, which can
// arrive after the person has typed the quantity and gone on, writes its own quantity (1) and price over the line.
// What was typed since the item was picked is put back, and kept while ERPNext's pricing steps finish. (A box still being
// typed in is looked after by vibe_keys4.js.)
(() => {
	if (window.vibe_typed) return;
	const FIELDS = ["qty", "rate"];
	const REPRICE = ["uom", "price_list_rate", "discount_percentage", "discount_amount", "conversion_factor"]; // the person asks for a new rate
	const DOCTYPES = ["Quotation", "Sales Order", "Delivery Note", "Sales Invoice", "POS Invoice", "Purchase Order", "Purchase Receipt", "Purchase Invoice"];
	const SETTLE_MS = 4500; // as long as vibe_last_rate.js may still change the rate
	const typed = {}; // line name: { item, qty, rate }
	window.vibe_typed = (cdn, field) => typed[cdn] && typed[cdn][field];

	document.addEventListener("change", (e) => {
		const t = e.target;
		const row = e.isTrusted && t.closest && t.closest(".grid-row");
		const field = row && t.getAttribute("data-fieldname");
		const cdn = row && row.getAttribute("data-name");
		if (!field || !cdn) return;
		if (REPRICE.includes(field) && typed[cdn]) delete typed[cdn].rate;
		if (!FIELDS.includes(field) || !String(t.value).trim()) return;
		(typed[cdn] = typed[cdn] || {})[field] = flt(t.value);
	}, true);

	// back in the item box: another item may be picked, with its own quantity and price. (Not when ERPNext confirms the item:
	// that comes a moment after the cursor has gone on to the quantity.)
	document.addEventListener("focusin", (e) => {
		const row = e.target.getAttribute && e.target.getAttribute("data-fieldname") === "item_code" && e.target.closest(".grid-row");
		if (row) delete typed[row.getAttribute("data-name")];
	}, true);

	const keep = (cdt, cdn, item) => {
		const until = Date.now() + SETTLE_MS;
		const step = () => {
			const row = locals[cdt] && locals[cdt][cdn];
			const mine = typed[cdn];
			if (!row || !mine || row.item_code !== item || row.docstatus) return;
			for (const f of FIELDS) {
				if (mine[f] === undefined || flt(row[f], 6) === flt(mine[f], 6)) continue;
				frappe.model.set_value(cdt, cdn, f, mine[f]);
			}
			if (Date.now() < until) setTimeout(step, 120);
		};
		step();
	};

	const watch = (frm) => {
		if (frm.vibe_keep_typed) return;
		frm.vibe_keep_typed = true;
		const call = frm.call;
		frm.call = function (opts, ...rest) {
			if (opts && opts.child && /get_item_details$/.test(opts.method || "")) {
				const { doctype: cdt, name: cdn, item_code: item } = opts.child;
				const then = opts.callback;
				opts.callback = function (r) {
					const row = locals[cdt] && locals[cdt][cdn];
					const mine = typed[cdn];
					// before ERPNext works out the line's totals from its own quantity
					if (row && mine && mine.qty !== undefined && row.item_code === item) {
						row.qty = mine.qty;
						row.stock_qty = flt(mine.qty) * (flt(row.conversion_factor) || 1);
					}
					const out = then && then.apply(this, arguments);
					keep(cdt, cdn, item);
					return out;
				};
			}
			return call.call(this, opts, ...rest);
		};
	};
	DOCTYPES.forEach((dt) => frappe.ui.form.on(dt, { setup: watch, onload: watch, refresh: watch }));
})();
