// Sales Invoice / Sales Order entry screen: the S.N. heading. (The customer's notes card: vibe_customer_card.js.)
(() => {
	const heading = (frm) => {
		const g = frm.fields_dict.items && frm.fields_dict.items.grid;
		if (!g) return;
		$(g.wrapper).find(".grid-heading-row .row-index span").first().text("S.N.");
	};

	["Sales Invoice", "Sales Order"].forEach((dt) => frappe.ui.form.on(dt, {
		refresh(frm) {
			heading(frm);
		},
		items_add(frm) {
			heading(frm);
		},
	}));
})();
