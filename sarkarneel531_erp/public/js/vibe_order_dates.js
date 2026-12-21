// The Delivery Date (Sales Order) and Required By (Purchase Order) boxes are hidden: an order here is not for a day.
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
})();
