// Supplier Payment: after Submit, go to the Purchase Invoice list showing only that supplier's invoices.
frappe.ui.form.on("Supplier Payment", {
	on_submit(frm) {
		const supplier = frm.doc.supplier;
		setTimeout(() => frappe.set_route("List", "Purchase Invoice", { supplier }), 800);
	},
});
