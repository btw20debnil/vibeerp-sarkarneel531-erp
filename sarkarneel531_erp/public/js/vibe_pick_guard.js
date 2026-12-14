// RG Spare: a safety net for picking an item. When a line is picked from the item list, the ERP asks the server to
// check the item before it keeps it. If that answer is late or lost (the server is busy), the line is left blank.
// Here: remember what was picked, and if the line is still empty a moment later, enter the same item again; if it
// still does not take, say so instead of leaving the line silently blank.
(() => {
	if (window.vibe_pick_guard) return;
	window.vibe_pick_guard = true;

	const CHECKS = [2500, 6000]; // ms after the pick

	const lineOf = (input) => {
		const row = input.closest && input.closest(".grid-row");
		if (!row || input.getAttribute("data-fieldname") !== "item_code" || !window.cur_frm) return null;
		const wrap = row.closest('.frappe-control[data-fieldtype="Table"]');
		const grid = wrap && cur_frm.fields_dict[wrap.getAttribute("data-fieldname")] && cur_frm.fields_dict[wrap.getAttribute("data-fieldname")].grid;
		return grid ? { cdt: grid.doctype, cdn: row.getAttribute("data-name") } : null;
	};

	const guard = (input, code) => {
		const line = lineOf(input);
		if (!line || !code) return;
		const empty = () => {
			const doc = window.locals && locals[line.cdt] && locals[line.cdt][line.cdn];
			return !!doc && !doc.item_code;
		};
		const typing = () => document.activeElement === input && input.value && input.value !== code;
		CHECKS.forEach((wait, i) => {
			setTimeout(() => {
				if (!empty() || typing()) return;
				if (i < CHECKS.length - 1) {
					frappe.model.set_value(line.cdt, line.cdn, "item_code", code);
				} else {
					frappe.show_alert({ message: __("{0} was not entered. Please pick it again.", [frappe.utils.escape_html(code)]), indicator: "orange" });
				}
			}, wait);
		});
	};

	// the list fires this on the box when a line is chosen (by Enter or by a click)
	document.addEventListener("awesomplete-select", (e) => {
		const t = e.target;
		const s = e.text;
		let code = s && (s.value !== undefined ? s.value : String(s));
		if (!code || !t) return;
		code = String(code);
		if (code.includes("::")) code = code.split("::")[0]; // an other-name line: the item is before the ::
		if (code.includes("__link_option")) return; // Create new, Advanced Search
		guard(t, code);
	}, true);
})();
