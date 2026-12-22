// Journal Entry like Tally: the Ledger box on each line lists customers, suppliers and accounts by name (with what each one
// is), and picking one fills in the line's party type, party and account (vibe_parts/journal_ledger.py). The amount that
// balances the entry comes on each new line by itself (ERPNext).
(() => {
	const DT = "Journal Entry Account";
	// every ledger of the store, loaded once per form: the box filters them as you type, with no wait
	let ledgers = null, kinds = {}, forCompany = null;
	const load = (frm) => {
		if (forCompany === frm.doc.company && ledgers) return Promise.resolve();
		forCompany = frm.doc.company;
		return frappe.xcall("sarkarneel531_erp.vibe_parts.journal_ledger.search", { txt: "", company: frm.doc.company, everything: 1 })
			.then((list) => {
				kinds = {};
				(list || []).forEach((r) => { kinds[r.value] = r.kind; });
				ledgers = (list || []).map((r) => ({ value: r.value, label: r.label, description: r.description }));
			});
	};
	const offer = (frm, cdn) => {
		const gr = frm.fields_dict.accounts.grid.grid_rows_by_docname[cdn];
		const control = gr && gr.on_grid_fields_dict && gr.on_grid_fields_dict.custom_ledger;
		if (control && ledgers && control.vibe_offered !== ledgers) {
			control.set_data(ledgers);
			control.vibe_offered = ledgers;
		}
	};
	const apply = (frm, cdt, cdn) => {
		const row = locals[cdt][cdn];
		if (!row || !row.custom_ledger) return;
		const name = row.custom_ledger;
		frappe.xcall("sarkarneel531_erp.vibe_parts.journal_ledger.resolve", { name, kind: row.custom_ledger_type || null, company: frm.doc.company })
			.then((r) => {
				if (!r || !r.account || locals[cdt][cdn].custom_ledger !== name) return;
				frappe.model.set_value(cdt, cdn, "custom_ledger_type", r.kind);
				frappe.model.set_value(cdt, cdn, "account", r.account).then(() => {
					frappe.model.set_value(cdt, cdn, "party_type", r.party_type || "");
					frappe.model.set_value(cdt, cdn, "party", r.party || "");
				});
			});
	};
	// a Ledger box being used gets the names (the row's box is made when the row opens)
	document.addEventListener("focusin", (e) => {
		const input = e.target;
		if (!input.getAttribute || input.getAttribute("data-fieldname") !== "custom_ledger" || !window.cur_frm || cur_frm.doctype !== "Journal Entry") return;
		const rowEl = input.closest(".grid-row");
		if (rowEl) load(cur_frm).then(() => offer(cur_frm, rowEl.getAttribute("data-name")));
	}, true);
	// the kind of the picked name (a customer and a supplier can share a name)
	document.addEventListener("awesomplete-selectcomplete", (e) => {
		const input = e.target;
		if (!input.getAttribute || input.getAttribute("data-fieldname") !== "custom_ledger" || !window.cur_frm) return;
		const rowEl = input.closest(".grid-row");
		const doc = rowEl && locals[DT] && locals[DT][rowEl.getAttribute("data-name")];
		if (doc && kinds[input.value]) doc.custom_ledger_type = kinds[input.value];
	}, true);
	frappe.ui.form.on(DT, {
		custom_ledger: apply,
	});
	frappe.ui.form.on("Journal Entry", {
		setup() {
			// the names come from a search as you type: the box keeps a picked name even after the list changes
			const df = frappe.meta.get_docfield(DT, "custom_ledger");
			if (df) df.ignore_validation = 1;
		},
		company(frm) { ledgers = null; load(frm); },
		refresh(frm) {
			load(frm);
			const df = frappe.meta.get_docfield(DT, "custom_ledger");
			if (df) df.ignore_validation = 1;
			// lines made before the Ledger box show their party or account in it
			(frm.doc.accounts || []).forEach((r) => {
				if (!r.custom_ledger && (r.party || r.account)) { r.custom_ledger = r.party || r.account; r.custom_ledger_type = r.party ? r.party_type : "Account"; }
			});
			frm.refresh_field("accounts");
		},
	});
})();
