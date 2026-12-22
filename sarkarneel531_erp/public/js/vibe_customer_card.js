// The customer's Notes and Description (Customer > Details, under Alias) on a calm card under the customer box, on every
// document where a customer is picked. Nothing shows when both are empty. Credit limits are not used here: the Customer's
// "Credit Limit" panel on its Overview tab is hidden (the table itself is hidden by customer_notes.py).
(() => {
	if (window.vibe_customer_card) return;
	window.vibe_customer_card = true;
	// document: the box that holds the customer, and when it holds one (a box shared with suppliers, leads...)
	const BOXES = {
		"Sales Invoice": { field: "customer" },
		"Sales Order": { field: "customer" },
		"POS Invoice": { field: "customer" },
		"Proforma Invoice": { field: "customer" },
		"Customer Payment": { field: "customer" },
		Quotation: { field: "party_name", when: (doc) => doc.quotation_to === "Customer" },
		"Payment Entry": { field: "party", when: (doc) => doc.party_type === "Customer" },
	};
	const esc = (t) => frappe.utils.escape_html(String(t || "").trim()).replace(/\n/g, "<br>");
	const card = (notes, description) => {
		const row = (label, text) => (text ? `<div style="display:flex;gap:10px;line-height:1.45;margin-top:2px">
			<span style="flex:0 0 74px;font-size:10.5px;letter-spacing:.04em;text-transform:uppercase;color:#6b7a90;padding-top:1px">${label}</span>
			<span style="flex:1;color:#2f3b4d">${text}</span></div>` : "");
		const body = row(__("Notes"), esc(notes)) + row(__("Description"), esc(description));
		return body ? `<div style="margin-top:6px;padding:7px 10px;background:#f3f7fb;border-left:3px solid #3a6ea5;border-radius:6px;font-size:12px">${body}</div>` : "";
	};
	const show = (frm) => {
		const box = BOXES[frm.doctype];
		if (!box || !frm.fields_dict[box.field]) return;
		const customer = (!box.when || box.when(frm.doc)) ? frm.doc[box.field] : null;
		if (!customer) return frm.set_df_property(box.field, "description", "");
		frappe.db.get_value("Customer", customer, ["custom_customer_notes", "custom_customer_description"]).then((r) => {
			if (frm.doc[box.field] !== customer) return;
			const v = (r && r.message) || {};
			frm.set_df_property(box.field, "description", card(v.custom_customer_notes, v.custom_customer_description));
		});
	};
	Object.entries(BOXES).forEach(([doctype, box]) => {
		const events = { refresh: show, [box.field]: show };
		if (doctype === "Quotation") events.quotation_to = show;
		if (doctype === "Payment Entry") events.party_type = show;
		frappe.ui.form.on(doctype, events);
	});
	// the Customer's Overview tab: no Credit Limit panel
	frappe.ui.form.on("Customer", {
		refresh(frm) {
			const hide = () => frm.wrapper && frm.wrapper.querySelectorAll("*").forEach((el) => {
				if (el.children.length === 0 && el.textContent.trim() === "Credit Limit") {
					const panel = el.closest(".dashboard-section, .widget, .card, [class*=card], [class*=chart], [class*=section]");
					if (panel && panel.style.display !== "none") panel.style.display = "none";
				}
			});
			setTimeout(hide, 400);
			setTimeout(hide, 1500);
		},
	});
})();
