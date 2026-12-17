// Supplier Payment / Customer Payment lists and the Supplier Payment form: cash sent to RG Spare shows Pending until RG Spare
// submits it, then Completed on both sides.
(() => {
	for (const dt of ["Supplier Payment", "Customer Payment"]) {
		const s = (frappe.listview_settings[dt] = frappe.listview_settings[dt] || {});
		s.add_fields = [...new Set([...(s.add_fields || []), "transfer_status", "docstatus"])];
		const prev = s.get_indicator;
		s.get_indicator = function (doc) {
			if (doc.transfer_status === "Pending") return [__("Pending"), "orange", "transfer_status,=,Pending"];
			if (doc.transfer_status === "Completed") return [__("Completed"), "green", "transfer_status,=,Completed"];
			return prev ? prev.apply(this, arguments) : undefined;
		};
	}
	frappe.ui.form.on("Supplier Payment", {
		refresh(frm) {
			if (frm.doc.transfer_status)
				frm.page.set_indicator(__(frm.doc.transfer_status), frm.doc.transfer_status === "Completed" ? "green" : "orange");
		},
	});
})();
