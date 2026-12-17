// Customer Payment: after Submit, go to the Sales Invoice list showing only that customer's invoices.
// A payment a store (like RG Shop-1) sent shows, above the form, the invoices it would clear (it follows the amount).
frappe.ui.form.on("Customer Payment", {
	refresh(frm) {
		if (frm.doc.docstatus !== 0 || !frm.doc.store_payment || !frm.doc.customer) return;
		frappe.call({
			method: "sarkarneel531_erp.vibe_parts.store_payment.preview",
			type: "GET",
			args: { customer: frm.doc.customer, amount: frm.doc.amount || 0 },
			callback(r) {
				const rows = (r.message || []).filter((i) => i.clears > 0);
				const text = rows.length
					? rows.map((i) => `${i.name}: ${format_currency(i.clears)}`).join(", ")
					: __("no open invoice");
				frm.set_intro(__("Paid by {0} ({1}). Clears: {2}. You can change the amount.", [frm.doc.customer, frm.doc.store_payment, text]), "blue");
			},
		});
	},
	amount(frm) {
		if (frm.doc.docstatus === 0 && frm.doc.store_payment) frm.trigger("refresh");
	},
	on_submit(frm) {
		const customer = frm.doc.customer;
		setTimeout(() => frappe.set_route("List", "Sales Invoice", { customer }), 800);
	},
});
