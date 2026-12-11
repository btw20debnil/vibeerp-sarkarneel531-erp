// Enter flow on item lines: Item -> Quantity -> Rate -> next row's Item (adds a row on the last one).
// With the item dropdown open, Enter enters the line the arrow keys are on (else the first), exactly as a click on it,
// then moves to Quantity. The dropdown's lines are not <li> elements here, so they are read as the list's children.
// (Replaces vibe_enter_key.js / vibe_enter_keys.js / vibe_item_enter.js: a new file name because the site caches
// the old copies.)
(() => {
	if (window.vibe_enter_pick) return;
	window.vibe_enter_pick = true;
	const DOCTYPES = ["Sales Invoice", "POS Invoice", "Purchase Order", "Purchase Receipt", "Purchase Invoice", "Sales Order", "Quotation", "Delivery Note", "Stock Entry"];
	const usable = (el) => el && !el.disabled && !el.readOnly && el.offsetParent !== null && el.type !== "checkbox" && el.type !== "hidden";
	const go = (el) => setTimeout(() => { el.focus(); el.select && el.select(); }, 0);

	const gridOf = (row) => {
		const wrap = row.closest('.frappe-control[data-fieldtype="Table"]');
		const fn = wrap && wrap.getAttribute("data-fieldname");
		return fn && window.cur_frm && cur_frm.fields_dict[fn] && cur_frm.fields_dict[fn].grid;
	};

	// The field's own control (a cell on an item line, or a field of the form).
	const controlOf = (row, fieldname) => {
		if (!fieldname) return null;
		if (row) {
			const grid = gridOf(row);
			const gr = grid && grid.grid_rows_by_docname && grid.grid_rows_by_docname[row.getAttribute("data-name")];
			return (gr && gr.on_grid_fields_dict && gr.on_grid_fields_dict[fieldname]) || null;
		}
		return (window.cur_frm && cur_frm.fields_dict[fieldname]) || null;
	};

	// The open dropdown of this box and the line the arrow keys are on (else the first line).
	const openList = (t, ctl) => {
		const aw = ctl && ctl.awesomplete;
		const ul = (aw && aw.ul) || t.closest(".awesomplete")?.querySelector('ul, [role="listbox"]') || null;
		if (!ul || !ul.children.length || ul.hasAttribute("hidden")) return null;
		if (aw && aw.opened === false) return null;
		const li = (aw && aw.index >= 0 && ul.children[aw.index]) || ul.querySelector('[aria-selected="true"]') || ul.children[0];
		return { aw, ul, li };
	};

	// Only if the dropdown itself did not take the Enter: enter the line as a mouse click would.
	const pickLine = ({ aw, li }) => {
		if (aw && typeof aw.select === "function") {
			try { return aw.select(li); } catch (err) { /* fall through to a click */ }
		}
		const opts = { bubbles: true, cancelable: true, button: 0 };
		li.dispatchEvent(new MouseEvent("mousedown", opts));
		li.dispatchEvent(new MouseEvent("click", opts));
	};

	const focusItem = (grid, name, tries = 0) => {
		const el = document.querySelector(`.grid-row[data-name="${name}"] [data-fieldname="item_code"] input`);
		if (usable(el)) return go(el);
		const gr = grid.grid_rows_by_docname && grid.grid_rows_by_docname[name];
		if (gr && tries === 1 && gr.activate) gr.activate();
		if (tries < 10) setTimeout(() => focusItem(grid, name, tries + 1), 120);
	};

	const nextRow = (grid, rowEl) => {
		const name = rowEl.getAttribute("data-name");
		const rows = grid.grid_rows || [];
		const i = rows.findIndex((r) => r.doc && r.doc.name === name);
		if (i >= 0 && rows[i + 1]) {
			const n = rows[i + 1].doc.name;
			if (rows[i + 1].activate) rows[i + 1].activate();
			return focusItem(grid, n);
		}
		grid.add_new_row(null, null, true);
		setTimeout(() => {
			const last = (grid.grid_rows || []).slice(-1)[0];
			if (last && last.doc) focusItem(grid, last.doc.name);
		}, 200);
	};

	// The line Enter adds after the last one stays empty: drop empty lines on save. A line with anything typed on it is
	// kept, and a document with only empty lines is left alone so the usual "item is required" message still shows.
	const blank = (r) => !r.item_code && !r.item_name && !r.description && !r.barcode && !flt(r.rate) && !flt(r.amount);
	const drop_blank_lines = (frm) => {
		const rows = frm.doc.items || [];
		const empty = rows.filter(blank);
		if (!empty.length || empty.length === rows.length) return;
		empty.forEach((r) => frappe.model.clear_doc(r.doctype, r.name));
		frm.refresh_field("items");
	};
	DOCTYPES.forEach((doctype) => frappe.ui.form.on(doctype, { validate: drop_blank_lines }));

	document.addEventListener("keydown", (e) => {
		if (e.key !== "Enter" || e.shiftKey || e.ctrlKey || e.altKey || e.isComposing) return;
		const t = e.target;
		if (!t || t.tagName !== "INPUT" || !window.cur_frm || !DOCTYPES.includes(cur_frm.doctype)) return;
		if (!t.closest(".form-layout") || t.type === "button" || t.type === "submit") return;
		const cell = t.closest("[data-fieldname]");
		const fieldname = cell && cell.getAttribute("data-fieldname");
		const row = t.closest(".grid-row");

		const list = openList(t, controlOf(row, fieldname));
		if (list) {
			// Let the dropdown take this Enter itself (it enters the highlighted line, as a click does), then stop it
			// there so the table does not also move on.
			const stopHere = (ev) => {
				t.removeEventListener("keydown", stopHere);
				ev.preventDefault();
				ev.stopPropagation();
			};
			t.addEventListener("keydown", stopHere);
			const before = t.value;
			setTimeout(() => {
				const stillOpen = list.ul.isConnected && !list.ul.hasAttribute("hidden") && list.ul.children.length;
				if (stillOpen || (!t.value && !before)) pickLine(list);
			}, 80);
			if (row && fieldname === "item_code") setTimeout(() => {
				const q = row.querySelector('[data-fieldname="qty"] input');
				if (usable(q)) go(q);
			}, 600);
			return;
		}

		if (!row) return;
		const grid = gridOf(row);
		let next = null;
		if (fieldname === "item_code") next = row.querySelector('[data-fieldname="qty"] input');
		else if (fieldname === "qty") next = row.querySelector('[data-fieldname="rate"] input, [data-fieldname="basic_rate"] input');
		if (usable(next)) {
			e.preventDefault();
			e.stopPropagation();
			return go(next);
		}
		if ((fieldname === "qty" || fieldname === "rate" || fieldname === "basic_rate") && grid) {
			e.preventDefault();
			e.stopPropagation();
			t.dispatchEvent(new Event("change", { bubbles: true }));
			setTimeout(() => nextRow(grid, row), 150);
		}
	}, true);
})();
