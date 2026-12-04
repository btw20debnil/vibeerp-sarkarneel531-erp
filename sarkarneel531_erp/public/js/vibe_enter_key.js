// Enter moves forward through fields; from Item to Quantity on item lines. Falls back to the
// standard behaviour when there is no next field or a suggestion list is being used.
(() => {
	if (window.vibe_enter_key) return;
	window.vibe_enter_key = true;
	const DOCTYPES = ["Sales Invoice", "POS Invoice", "Purchase Order", "Purchase Receipt", "Purchase Invoice", "Sales Order", "Quotation", "Delivery Note"];

	const usable = (el) => el && !el.disabled && !el.readOnly && el.offsetParent !== null && el.type !== "checkbox" && el.type !== "hidden";

	document.addEventListener("keydown", (e) => {
		if (e.key !== "Enter" || e.shiftKey || e.ctrlKey || e.altKey || e.isComposing) return;
		const t = e.target;
		if (!t || t.tagName !== "INPUT" || !window.cur_frm || !DOCTYPES.includes(cur_frm.doctype)) return;
		if (!t.closest(".form-layout")) return;
		if (t.type === "button" || t.type === "submit") return;
		// a suggestion list that is open (visible items): let the standard behaviour pick
		const ul = t.closest(".awesomplete")?.querySelector("ul");
		if (ul && !ul.hasAttribute("hidden") && ul.offsetParent !== null && ul.querySelector("li")) return;

		let next = null;
		const cell = t.closest("[data-fieldname]");
		const fieldname = cell && cell.getAttribute("data-fieldname");
		const row = t.closest(".grid-row");
		if (row && fieldname === "item_code") {
			next = row.querySelector('[data-fieldname="qty"] input');
		}
		if (!usable(next)) {
			const scope = row || t.closest(".form-layout");
			const all = Array.from(scope.querySelectorAll("input, select")).filter(usable);
			const i = all.indexOf(t);
			next = i >= 0 ? all[i + 1] : null;
		}
		if (!usable(next)) return;
		e.preventDefault();
		e.stopPropagation();
		setTimeout(() => {
			next.focus();
			if (next.select) next.select();
		}, 150);
	}, true);
})();
