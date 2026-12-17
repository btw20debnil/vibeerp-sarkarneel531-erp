// Customer Payment: after Submit, go to the Sales Invoice list showing only that customer's invoices.
// Cash a store (like RG Shop-1) sent shows as Pending until it is submitted, then Completed.
frappe.ui.form.on("Customer Payment", {
	refresh(frm) {
		if (!frm.doc.store_payment) return;
		if (frm.doc.docstatus === 0)
			frm.set_intro(__("Cash sent by {0} ({1}). Count it, change the amount if it is different, then Submit. It clears {0}'s oldest invoices first.",
				[frm.doc.customer, frm.doc.store_payment]), "blue");
		frm.page.set_indicator(frm.doc.docstatus === 1 ? __("Completed") : __("Pending"), frm.doc.docstatus === 1 ? "green" : "orange");
	},
	on_submit(frm) {
		const customer = frm.doc.customer;
		setTimeout(() => frappe.set_route("List", "Sales Invoice", { customer }), 800);
	},
});
