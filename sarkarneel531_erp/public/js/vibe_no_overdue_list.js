// The Delivery Date is hidden and filled with the order's own date, so ERPNext would call every order Overdue from the next day.
(() => {
	const s = frappe.listview_settings["Sales Order"];
	if (!s || !s.get_indicator || s.vibe_no_overdue) return;
	s.vibe_no_overdue = true;
	const own = s.get_indicator;
	s.get_indicator = function (doc) {
		return own.call(this, Object.assign({}, doc, { delivery_date: frappe.datetime.get_today() }));
	};
})();
