// Customer Payment: after Submit, go to the Sales Invoice list showing only that customer's invoices.
frappe.ui.form.on("Customer Payment", {
	on_submit(frm) {
		const customer = frm.doc.customer;
		setTimeout(() => frappe.set_route("List", "Sales Invoice", { customer }), 800);
	},
});
