// Sales Invoice: typing ahead after an item is picked no longer loses what was typed.
// Frappe needs a moment after you press Enter in the Item box: the list has to load, then the item's details come from the
// server and reset the line. Keys typed in that moment went into the wrong box or were wiped (item name blank, Rate back to 0).
// Now Enter in the Item box waits for the list, picks the first (or highlighted) item, waits for the item details to finish,
// and only then plays back the keys typed in the meantime (Tab, Quantity, Tab, Rate ...), one step at a time.
(function () {
	const ITEM_BOX = '.grid-row input[data-fieldname="item_code"]';
	const ROW_INPUT = 'input:not([type=hidden]):not([disabled]),select,textarea';
	let buffering = false;
	let buffer = [];
	let last_input = 0;
	let last_search = 0; // when the latest item search was sent
	if (window.jQuery) {
		jQuery(document).ajaxSend((e, xhr, opts) => {
			if (opts && opts.url && opts.url.includes("search_link")) last_search = Date.now();
		});
	}

	const busy = () => frappe.request && frappe.request.ajax_count > 0;
	const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
	const is_item_box = (el) => el && el.matches && el.matches(ITEM_BOX);

	async function quiet(max_ms) {
		// no server call running for about 150 ms in a row
		const t0 = Date.now();
		let calm = 0;
		while (Date.now() - t0 < max_ms) {
			if (busy()) calm = 0;
			else if (++calm >= 6) return;
			await sleep(25);
		}
	}

	function focus_next(shift) {
		const el = document.activeElement;
		const row = el && el.closest && el.closest(".grid-row");
		if (!row) return;
		const all = [...row.querySelectorAll(ROW_INPUT)].filter((e) => e.offsetParent !== null);
		const next = all[all.indexOf(el) + (shift ? -1 : 1)];
		if (next) next.focus();
		else el.blur(); // last box of the line: leaving it saves what was typed, as Tab does
	}

	async function replay(k) {
		const el = document.activeElement;
		const in_box = el && (el.tagName === "INPUT" || el.tagName === "TEXTAREA");
		if (k.key.length === 1) {
			if (in_box) document.execCommand("insertText", false, k.key);
		} else if (k.key === "Backspace") {
			if (in_box) document.execCommand("delete");
		} else if (k.key === "Tab") {
			focus_next(k.shift);
			await sleep(40);
			await quiet(3000); // the box just left may start server calls (Quantity does); let them end before typing on
		}
	}

	async function pick(box, aw) {
		buffering = true;
		buffer = [];
		const t0 = Date.now();
		try {
			// 1. wait for the search for what was typed
			while (Date.now() - t0 < 4000) {
				const since = Date.now() - last_input;
				// the list must come from a search made after the last key, not an older one
				if (last_search > last_input && !busy() && aw.opened && aw.ul.children.length) break;
				if (since >= 900 && !busy()) break; // nothing came back
				await sleep(25);
			}
			// 2. pick the highlighted item, else the first
			if (aw.opened && aw.ul.children.length) {
				aw.goto(aw.index > -1 ? aw.index : 0);
				aw.select();
			}
			// 3. wait for the item details to finish
			await sleep(60);
			await quiet(5000);
		} finally {
			buffering = false;
			const keys = buffer;
			buffer = [];
			for (const k of keys) await replay(k);
		}
	}

	document.addEventListener(
		"input",
		(e) => {
			if (is_item_box(e.target)) last_input = Date.now();
		},
		true
	);

	document.addEventListener(
		"keydown",
		(e) => {
			if (buffering) {
				if (e.ctrlKey || e.metaKey || e.altKey || e.key === "Escape") return;
				e.preventDefault();
				e.stopPropagation();
				buffer.push({ key: e.key, shift: e.shiftKey });
				return;
			}
			if (e.key !== "Enter" || !is_item_box(e.target) || !e.target.value) return;
			const aw = window.Awesomplete && Awesomplete.all.find((a) => a.input === e.target);
			if (!aw) return;
			e.preventDefault();
			e.stopPropagation();
			pick(e.target, aw);
		},
		true
	);
})();
