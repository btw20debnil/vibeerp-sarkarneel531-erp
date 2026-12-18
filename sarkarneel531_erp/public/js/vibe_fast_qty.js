// Sales Invoice: changing Quantity no longer waits on two server round trips.
// ERPNext's own qty handler sends the whole invoice to the server (price list, then pricing rules) every time a Quantity
// is typed, and those calls grow with every row. With no Pricing Rule set up, they change nothing, so the amounts are
// worked out in the browser only. If any Pricing Rule exists, the standard handler runs unchanged.
(function () {
	let rules_exist = null; // null = not known yet, so the standard handler runs until it is
	function load_rules() {
		if (rules_exist !== null || load_rules.asked) return;
		load_rules.asked = true;
		frappe.db.count("Pricing Rule").then((n) => (rules_exist = n > 0)).catch(() => (rules_exist = true));
	}

	function patch(frm) {
		load_rules();
		const cs = frm.cscript;
		if (cs.__vibe_fast_qty || typeof cs.qty !== "function") return;
		cs.__vibe_fast_qty = true;
		const standard = cs.qty;
		cs.qty = function (doc, cdt, cdn) {
			const item = frappe.get_doc(cdt, cdn);
			if (rules_exist !== false || (this.is_a_mapped_document && this.is_a_mapped_document(item))) {
				return standard.call(this, doc, cdt, cdn);
			}
			this.conversion_factor(doc, cdt, cdn, true);
			this.calculate_stock_uom_rate(doc, cdt, cdn);
			this.calculate_taxes_and_totals();
		};
	}

	frappe.ui.form.on("Sales Invoice", {
		setup: patch,
		onload: patch,
		refresh: patch,
	});
})();
