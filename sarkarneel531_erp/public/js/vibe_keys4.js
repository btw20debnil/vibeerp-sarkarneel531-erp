// Keyboard entry, like Tally (replaces vibe_keys3.js; a new file name because the site caches the old copy).
// Enter: next column on the item table; after the last column, the next line (added if needed).
// Backspace: previous column / previous line. It never erases. Shift+Backspace erases a letter.
// The "Billed as" box is skipped both ways (it is still there to click into).
// Moving into a filled box and typing replaces the value. A second click in the box edits it instead.
// With a dropdown open, Enter picks the line only if the user typed or used the arrows in that box.
// In a line's link box (item, warehouse...) half-typed text is never entered as it stands: Enter waits for the list
// to load and picks from it, and if nothing matches the text stays where it is. The box is never blanked.
(() => {
	if (window.vibe_keys) return;
	window.vibe_keys = true;
	const DOCTYPES = ["Sales Invoice", "POS Invoice", "Purchase Order", "Purchase Receipt", "Purchase Invoice", "Sales Order", "Quotation", "Delivery Note", "Stock Entry", "Material Request", "Supplier Quotation", "Stock Reconciliation", "Journal Entry"];
	const BOXES = "input[data-fieldname], select[data-fieldname]";
	const SKIPPED = ["custom_billed_as"]; // boxes the Enter and Backspace keys pass over
	const typeable = (t) => t && t.tagName === "INPUT" && !["checkbox", "radio", "button", "submit", "file", "range", "hidden"].includes(t.type);
	const usable = (el) => el && !el.disabled && !el.readOnly && el.offsetParent !== null && el.type !== "checkbox" && el.type !== "hidden";
	// the cursor moves at once, so a key typed straight after Enter lands in the new box; the text is selected a moment later
	const go = (el) => { el.focus(); setTimeout(() => { if (document.activeElement === el && el.select) el.select(); }, 0); };

	let fresh = null; // the box just moved into: typing replaces its value
	let touched = false; // typed or arrowed in the current box
	let arrowed = false; // moved the highlight since the last typing
	let typedAt = 0; // when the user last typed
	let waiting = null; // box whose Enter is waiting for its list
	let pressed = null; // box being clicked for the first time

	const onForm = (t) => t && t.closest && t.closest(".form-layout, .modal");
	document.addEventListener("focusin", (e) => {
		const t = e.target;
		touched = false;
		arrowed = false;
		fresh = null;
		if (!typeable(t) || !onForm(t)) return;
		fresh = t;
		const row = t.closest(".grid-row");
		if (row && t.getAttribute("data-fieldname") === "item_code") {
			const ctl = controlOf(row, "item_code");
			if (ctl && ctl.awesomplete) ctl.awesomplete.maxItems = 1002; // 1000 items and the two links under them
		}
		setTimeout(() => { if (fresh === t && document.activeElement === t && t.value) t.select(); }, 0);
	}, true);
	document.addEventListener("mousedown", (e) => {
		const t = e.target;
		pressed = null;
		if (!typeable(t)) return;
		if (document.activeElement === t) fresh = null; // second click: edit the value
		else pressed = t;
	}, true);
	document.addEventListener("mouseup", (e) => {
		if (pressed && e.target === pressed) {
			e.preventDefault();
			pressed.select();
		}
		pressed = null;
	}, true);
	document.addEventListener("input", (e) => {
		if (e.target !== document.activeElement) return;
		touched = true;
		arrowed = false;
		typedAt = Date.now();
		fresh = null;
	}, true);

	// ERPNext's answer for an item arrives a moment after the cursor has moved on and redraws the line with its own quantity (1)
	// and rate. A box the user is typing in (a number or a plain text box) keeps what is typed: it goes in when they leave the box.
	let typing = null;
	const release = () => {
		if (typing) delete typing.select;
		typing = null;
	};
	document.addEventListener("input", (e) => {
		const t = e.target;
		if (!e.isTrusted || t === typing || !typeable(t) || !t.closest(".grid-row")) return;
		release();
		typing = t;
		// the form selects the text of the current box again after that answer, and the next key would replace it
		t.select = () => {};
	}, true);
	["change", "focusin", "focusout"].forEach((ev) => document.addEventListener(ev, release, true));
	const held = (input) => !!input && typing === input && document.activeElement === input;
	{
		// the class that really holds the method (ERPNext puts a class of its own in place of ControlData, for phone numbers)
		let proto = frappe.ui.form.ControlInt && frappe.ui.form.ControlInt.prototype;
		while (proto && !Object.prototype.hasOwnProperty.call(proto, "set_formatted_input")) proto = Object.getPrototypeOf(proto);
		if (proto) {
			const own = proto.set_formatted_input;
			proto.set_formatted_input = function () {
				if (held(this.input) && ["Data", "Int", "Float", "Currency", "Percent"].includes(this.df?.fieldtype)) return;
				return own.apply(this, arguments);
			};
		}
	}

	const gridOf = (row) => {
		const wrap = row.closest('.frappe-control[data-fieldtype="Table"]');
		const fn = wrap && wrap.getAttribute("data-fieldname");
		return fn && window.cur_frm && cur_frm.fields_dict[fn] && cur_frm.fields_dict[fn].grid;
	};
	const boxes = (row) => Array.from(row.querySelectorAll(BOXES)).filter(usable);
	// The box one step on (dir 1) or back (dir -1) from this field, passing over the skipped ones.
	const neighbour = (row, fieldname, dir) => {
		const list = boxes(row);
		let i = list.findIndex((el) => el.getAttribute("data-fieldname") === fieldname);
		if (i < 0) return null;
		i += dir;
		// a form can pass over more boxes on a line (Journal Entry: the amount column of the other side)
		const extra = (el) => window.vibe_skip_box && window.vibe_skip_box(row, el.getAttribute("data-fieldname"));
		while (list[i] && (SKIPPED.includes(list[i].getAttribute("data-fieldname")) || extra(list[i]))) i += dir;
		return list[i] || null;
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

	// Half-typed search text that was never picked would be thrown away on leaving, and the old value with it:
	// put the line's value back first.
	const keepValue = (t, row, grid, fieldname) => {
		const ctl = controlOf(row, fieldname);
		if (!touched || !t.value || !ctl || !["Link", "Autocomplete"].includes(ctl.df && ctl.df.fieldtype)) return;
		const doc = window.locals && locals[grid.doctype] && locals[grid.doctype][row.getAttribute("data-name")];
		const value = (doc && doc[fieldname]) || "";
		if (t.value === value) return;
		t.value = value;
		ctl.awesomplete && ctl.awesomplete.close && ctl.awesomplete.close();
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

	// A line of the list that is a record (or another name of one), not "Create new", "Advanced Search" or a note.
	const isRecord = ({ aw, ul, li }) => {
		const s = aw && aw.suggestions && aw.suggestions[Array.prototype.indexOf.call(ul.children, li)];
		const value = String((s && s.value) || "");
		return !!value && (!value.includes("__link_option") || value.includes("::"));
	};

	// Enter in a line's link box after typing or arrowing: wait until the list for the typed text has arrived
	// (no typing for a moment, nothing still loading), then enter the highlighted line and move on.
	const enterLink = (t, row, grid, fieldname, ctl) => {
		if (waiting === t) return; // Enter pressed again while waiting
		waiting = t;
		const text = t.value;
		const started = Date.now();
		let calm = 0;
		let reopened = false;
		const stop = () => { waiting = null; };
		const step = () => {
			// the user typed more or went elsewhere: this Enter no longer applies
			if (document.activeElement !== t || t.value !== text) return stop();
			const loading = Date.now() - typedAt < 800 || (frappe.request && frappe.request.ajax_count > 0);
			calm = loading ? 0 : calm + 1;
			if (calm < 2 && Date.now() - started < 8000) return setTimeout(step, 120);
			const list = openList(t, ctl);
			if (list && (arrowed || isRecord(list))) {
				stop();
				pickLine(list);
				return forward(grid, row, fieldname);
			}
			if (!list && !reopened) {
				// the list was closed (Esc, a redraw): ask for it again
				reopened = true;
				calm = 0;
				typedAt = Date.now();
				t.dispatchEvent(new Event("input", { bubbles: true }));
				return setTimeout(step, 120);
			}
			stop();
			frappe.show_alert({ message: __("Nothing matches {0}", [frappe.utils.escape_html(text)]), indicator: "orange" });
			t.select();
		};
		step();
	};

	// Tab or Enter in a line's link box (item, warehouse, unit...) after typing. The list is picked from the moment it belongs to the text as typed (Frappe
	// keeps each list under the text it was fetched for) and its highlighted line matches; until then the key waits for it,
	// so a quick Tab is never lost and never takes a line from the list of a shorter text.
	const plain = (s) => String(s || "").toLowerCase().replace(/[^\p{L}\p{N}]+/gu, "");
	const enterItem = (t, row, grid, fieldname, ctl) => {
		if (waiting === t) return;
		waiting = t;
		const text = t.value;
		const started = Date.now();
		let quietSince = 0;
		let asked = false;
		const stop = () => { waiting = null; };
		const step = () => {
			if (document.activeElement !== t || t.value !== text) return stop();
			const of = ctl.get_options ? ctl.get_options() : ctl.df.options;
			const cache = ctl.$input && ctl.$input.cache && ctl.$input.cache[of];
			if (of !== "Item" && !asked && (!cache || cache[text] == null)) {
				asked = true; // only the item box searches at once; the others wait half a second after the last key
				ctl.on_input && ctl.on_input();
			}
			const list = cache && cache[text] != null ? openList(t, ctl) : null;
			const usableLine = list && isRecord(list);
			const at = list && list.aw && list.aw.suggestions && list.aw.suggestions[Array.prototype.indexOf.call(list.ul.children, list.li)];
			const matches = at && [at.label, String(at.value).split("::")[0]].some((v) => plain(v).includes(plain(text)));
			const busy = !cache || cache[text] == null || (frappe.request && frappe.request.ajax_count > 0);
			if (busy) quietSince = 0;
			else if (!quietSince) quietSince = Date.now();
			const settled = quietSince && Date.now() - quietSince > 250;
			if (usableLine && (arrowed || matches || settled)) {
				stop();
				pickLine(list);
				return forward(grid, row, fieldname);
			}
			if (!settled && Date.now() - started < 8000) return setTimeout(step, 15);
			stop();
			if (cache && cache[text] != null && !list) {
				// the list was closed (Esc): the slower way asks for it again
				return enterLink(t, row, grid, fieldname, ctl);
			}
			frappe.show_alert({ message: __("Nothing matches {0}", [frappe.utils.escape_html(text)]), indicator: "orange" });
			t.select();
		};
		step();
	};

	// A line of the open list chosen with the arrow keys is what the user sees and wants: take it and move on at once.
	const takeArrowed = (t, row, grid, fieldname, ctl) => {
		if (!arrowed || !ctl || !ctl.df || ctl.df.fieldtype !== "Link") return false;
		const list = openList(t, ctl);
		if (!list || !isRecord(list)) return false; // "Create new", "Advanced Search": the usual way
		waiting = null;
		pickLine(list);
		forward(grid, row, fieldname);
		return true;
	};

	// Open a line and put the cursor in its first (or last) box.
	const focusLine = (grid, name, last, tries = 0) => {
		const row = document.querySelector(`.grid-row[data-name="${name}"]`);
		const list = row ? boxes(row) : [];
		if (list.length > 1) return go(list[last ? list.length - 1 : 0]);
		const gr = grid.grid_rows_by_docname && grid.grid_rows_by_docname[name];
		if (gr && gr.activate && tries % 20 === 1) gr.activate();
		if (tries < 100) setTimeout(() => focusLine(grid, name, last, tries + 1), 15);
	};
	// Going to another line redraws this one: leave the box first, so what was typed in it is entered.
	const leaveBox = () => {
		const a = document.activeElement;
		if (a && a.blur && a.closest && a.closest(".grid-row")) a.blur();
	};
	const lineAt = (grid, row, step) => {
		const rows = grid.grid_rows || [];
		const i = rows.findIndex((r) => r.doc && r.doc.name === row.getAttribute("data-name"));
		return i >= 0 ? rows[i + step] : null;
	};

	const forward = (grid, row, fieldname) => {
		const to = neighbour(row, fieldname, 1);
		if (to) return go(to);
		leaveBox();
		const next = lineAt(grid, row, 1);
		// a form can end the entry at its last line instead of adding one (Journal Entry: balanced, "Accept?")
		if (!next && window.vibe_line_end && window.vibe_line_end(grid, row)) return;
		if (next) {
			next.activate && next.activate();
			return focusLine(grid, next.doc.name);
		}
		const made = grid.add_new_row(null, null, true);
		const added = (made && made.name && made) || ((grid.grid_rows || []).slice(-1)[0] || {}).doc;
		if (added) focusLine(grid, added.name);
	};
	const back = (grid, row, fieldname) => {
		const to = neighbour(row, fieldname, -1);
		if (to) return go(to);
		const prev = lineAt(grid, row, -1);
		if (prev) {
			leaveBox();
			prev.activate && prev.activate();
			focusLine(grid, prev.doc.name, true);
		}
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
		const t = e.target;
		if (!t || e.ctrlKey || e.altKey || e.metaKey || e.isComposing) return;
		const isBox = typeable(t) || t.tagName === "SELECT";
		if (!isBox || !onForm(t)) return;
		if (["ArrowLeft", "ArrowRight", "Home", "End"].includes(e.key)) { fresh = null; return; }
		if (["ArrowUp", "ArrowDown"].includes(e.key)) { touched = true; arrowed = true; return; }
		// typing into a box just moved into replaces its value, even one filled in after the cursor arrived
		if (e.key.length === 1) { if (fresh === t && t.select) t.select(); return; }

		if (e.key === "Tab" && !e.shiftKey) {
			const line = t.closest(".grid-row");
			const table = line && window.cur_frm && DOCTYPES.includes(cur_frm.doctype) && gridOf(line);
			const field = t.closest("[data-fieldname]")?.getAttribute("data-fieldname");
			const box = table && controlOf(line, field);
			if (box && takeArrowed(t, line, table, field, box)) {
				e.preventDefault();
				e.stopPropagation();
				return;
			}
			// any other Tab is the browser's own
			if (!box || !touched || !t.value.trim() || !box.awesomplete || box.df?.fieldtype !== "Link") return;
			e.preventDefault();
			e.stopPropagation();
			if (!e.repeat) enterItem(t, line, table, field, box);
			return;
		}

		// Shift+Backspace is left to the browser, so it erases as usual
		if ((e.key !== "Enter" && e.key !== "Backspace") || e.shiftKey) return;
		const row = t.closest(".grid-row");
		const grid = row && window.cur_frm && DOCTYPES.includes(cur_frm.doctype) && gridOf(row);
		const cell = t.closest("[data-fieldname]");
		const fieldname = cell && cell.getAttribute("data-fieldname");

		if (e.key === "Backspace") {
			if (!grid) {
				// the fields above the lines: never wipe a value just moved into
				if (fresh === t && t.value && window.cur_frm && DOCTYPES.includes(cur_frm.doctype) && t.closest(".form-layout")) e.preventDefault();
				return;
			}
			e.preventDefault();
			e.stopPropagation();
			if (e.repeat) return;
			keepValue(t, row, grid, fieldname);
			back(grid, row, fieldname);
			return;
		}

		if (!window.cur_frm || !DOCTYPES.includes(cur_frm.doctype) || !t.closest(".form-layout")) return;
		const ctl = controlOf(row, fieldname);
		if (grid && !e.repeat && takeArrowed(t, row, grid, fieldname, ctl)) {
			e.preventDefault();
			e.stopPropagation();
			return;
		}
		if (grid && touched && t.value.trim() && ctl && ctl.awesomplete && ctl.df && ctl.df.fieldtype === "Link") {
			e.preventDefault();
			e.stopPropagation();
			if (!e.repeat) enterItem(t, row, grid, fieldname, ctl);
			return;
		}
		const list = openList(t, ctl);
		if (list && (touched || !grid)) {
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
			if (grid) setTimeout(() => forward(grid, row, fieldname), 100);
			return;
		}
		if (!grid) return;
		// nothing typed or arrowed here: keep the value as it is (an open dropdown must not change it) and move on
		e.preventDefault();
		e.stopPropagation();
		// leaving the box enters what was typed, exactly as Tab does (a made-up "change" here would not count as typed)
		forward(grid, row, fieldname);
	}, true);
})();
