// "Billed as" follows the item (Viberp): when the item in a line is changed, Billed as is reset to the new item's own name,
// unless the name was just picked in the alias side panel (that pick sets Billed as itself).
(() => {
	if (window.vibe_billed_follow) return;
	window.vibe_billed_follow = true;
	const LINES = ["Quotation Item", "Sales Order Item", "Delivery Note Item", "Sales Invoice Item", "POS Invoice Item",
		"Purchase Order Item", "Purchase Receipt Item", "Purchase Invoice Item"];
	const handler = {
		item_code(frm, cdt, cdn) {
			const row = locals[cdt] && locals[cdt][cdn];
			if (!row || !row.item_code || !frappe.meta.has_field(cdt, "custom_billed_as")) return;
			const pick = window.vibe_alias_choice;
			if (pick && !pick.used && pick.dname === cdn && pick.code === row.item_code) { pick.used = true; return; }
			setTimeout(() => {
				const r = locals[cdt] && locals[cdt][cdn];
				if (!r || r.item_code !== row.item_code) return;
				const p = window.vibe_alias_choice;
				if (p && p.dname === cdn && p.code === r.item_code && !p.used) { p.used = true; return; }
				frappe.model.set_value(cdt, cdn, "custom_billed_as", r.item_name || r.item_code);
			}, 500);
		},
	};
	LINES.forEach((dt) => frappe.ui.form.on(dt, handler));
})();
