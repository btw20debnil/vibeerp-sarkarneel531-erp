// Sales Invoice entry screen: blue "Item Name", S.N. heading, credit status under the customer.
(() => {
	if (!document.getElementById("vibe-sales-entry-css")) {
		const st = document.createElement("style");
		st.id = "vibe-sales-entry-css";
		st.textContent = '[data-fieldname="custom_billed_as"] .static-area, [data-fieldname="custom_billed_as"] input, [data-fieldname="custom_billed_as"] .ellipsis { color: #1a4fd8 !important; }';
		document.head.appendChild(st);
	}

	const showCredit = (frm) => {
		if (!frm.doc.customer) {
			frm.set_df_property("customer", "description", "");
			return;
		}
		const customer = frm.doc.customer;
		frappe.call({
			method: "sarkarneel531_erp.vibe_parts.credit_status.get_credit_status",
			args: { customer, company: frm.doc.company },
			callback: (r) => {
				if (frm.doc.customer !== customer) return;
				const text = r.message || "";
				const colour = text === "NO CREDIT" ? "#c0392b" : "#1a7f37";
				frm.set_df_property("customer", "description", text ? `<b style="color:${colour}">${frappe.utils.escape_html(text)}</b>` : "");
			},
		});
	};

	const heading = (frm) => {
		const g = frm.fields_dict.items && frm.fields_dict.items.grid;
		if (!g) return;
		$(g.wrapper).find(".grid-heading-row .row-index span").first().text("S.N.");
	};

	frappe.ui.form.on("Sales Invoice", {
		refresh(frm) {
			showCredit(frm);
			heading(frm);
		},
		customer(frm) {
			showCredit(frm);
		},
		items_add(frm) {
			heading(frm);
		},
	});
})();
