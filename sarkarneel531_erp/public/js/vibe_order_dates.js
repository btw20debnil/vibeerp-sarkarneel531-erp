// The Delivery Date (Sales Order), Required By (Purchase Order) and Payment Due Date (invoices) boxes are hidden.
// ERPNext's screen still asks for them on every line before saving, so an empty one gets the order's own date first
// (the server does the same, order_dates.py).
(() => {
	if (window.vibe_order_dates) return;
	window.vibe_order_dates = true;
	const fill = (field) => (frm) => {
		const day = frm.doc.transaction_date || frappe.datetime.get_today();
		if (!frm.doc[field]) frm.doc[field] = day;
		(frm.doc.items || []).forEach((row) => { if (!row[field]) row[field] = frm.doc[field]; });
	};
	frappe.ui.form.on("Sales Order", { validate: fill("delivery_date") });
	frappe.ui.form.on("Purchase Order", { validate: fill("schedule_date") });
	// the hidden Payment Due Date follows the invoice date (a purchase: the supplier's bill date, if given)
	const due = (frm) => {
		if (frm.doc.payment_terms_template) return;
		const day = (frm.doc.doctype === "Purchase Invoice" && frm.doc.bill_date) || frm.doc.posting_date || frappe.datetime.get_today();
		if (!frm.doc.due_date || frm.doc.due_date < day) frm.doc.due_date = day;
	};
	["Sales Invoice", "Purchase Invoice", "POS Invoice"].forEach((dt) => frappe.ui.form.on(dt, { validate: due }));
})();
