// Journal Entry like Tally's journal voucher (vibe_parts/journal_ledger.py does the saving side):
// - each line has one Ledger box: customers, suppliers and accounts together, A-Z, matched on the name as you type, with
//   the typed letters in blue. Picking one fills in the line's party type, party and account.
// - each line is "By" (debit) or "To" (credit). A line with no amount yet takes the side that balances the lines above it,
//   so the first line is By and the next one To, already holding the balancing amount (ERPNext puts it there).
//   In an amount box the keys B / D make the line By and T / C make it To; a click on By / To does the same.
// - under the ledger: "Cur Bal", the ledger's balance with this entry's amounts in it, Dr or Cr, changing as you type.
// - Enter goes from the ledger to the line's own amount only. When debit and credit match, Enter on the last line asks
//   "Accept?": Yes saves (and submits, for logins that may submit) and opens the next blank entry.
(() => {
	const DT = "Journal Entry Account";
	const JE = "Journal Entry";
	const DR = "debit_in_account_currency";
	const CR = "credit_in_account_currency";
	const isJE = () => window.cur_frm && cur_frm.doctype === JE;

	// ---- the ledger list -------------------------------------------------------------------------------------------
	let ledgers = null, kinds = {}, labels = {}, forCompany = null;
	const load = (frm) => {
		if (forCompany === frm.doc.company && ledgers) return Promise.resolve();
		forCompany = frm.doc.company;
		return frappe.xcall("sarkarneel531_erp.vibe_parts.journal_ledger.search", { txt: "", company: frm.doc.company, everything: 1 })
			.then((list) => {
				kinds = {};
				labels = {};
				(list || []).forEach((r) => { kinds[r.value] = r.kind; labels[r.value] = r.label; });
				ledgers = (list || []).map((r) => ({ value: r.value, label: r.label, description: r.kind }));
			});
	};
	const escape = (s) => frappe.utils.escape_html(String(s || ""));
	const marked = (label, typed) => {
		const at = typed ? label.toLowerCase().indexOf(typed.toLowerCase()) : -1;
		if (at < 0) return escape(label);
		return escape(label.slice(0, at)) + '<mark class="vibe-hit">' + escape(label.slice(at, at + typed.length)) + "</mark>" + escape(label.slice(at + typed.length));
	};
	const offer = (frm, cdn) => {
		const gr = frm.fields_dict.accounts.grid.grid_rows_by_docname[cdn];
		const control = gr && gr.on_grid_fields_dict && gr.on_grid_fields_dict.custom_ledger;
		if (!control || !ledgers || control.vibe_offered === ledgers) return;
		control.set_data(ledgers);
		control.vibe_offered = ledgers;
		const aw = control.awesomplete;
		if (!aw) return;
		aw.maxItems = 100000; // the whole list, as Tally shows it
		aw.ul.classList.add("vibe-ledger-list");
		// matched on the name only (not on "Customer" / "Account")
		aw.filter = (item, input) => (labels[item.value] || item.label || "").toLowerCase().includes(String(input || "").trim().toLowerCase());
		aw.item = (item, input) => {
			const label = labels[item.value] || item.label || item.value;
			const li = document.createElement("li");
			li.setAttribute("aria-selected", "false");
			li.innerHTML = `<a><p><strong>${marked(label, String(input || "").trim())}</strong><span class="vibe-ledger-kind">${escape(kinds[item.value] || "")}</span></p></a>`;
			return li;
		};
	};

	// ---- the lines, with what is being typed -----------------------------------------------------------------------
	const gridOf = (frm) => frm.fields_dict.accounts && frm.fields_dict.accounts.grid;
	const liveAmount = (gr, field) => {
		const c = gr && gr.on_grid_fields_dict && gr.on_grid_fields_dict[field];
		const open = gr && gr.row && gr.row.hasClass && gr.row.hasClass("editable-row");
		if (open && c && c.$input && c.$input.is(":visible")) return flt(c.$input.val());
		return flt(gr && gr.doc && gr.doc[field]);
	};
	const lines = (frm) => {
		const grid = gridOf(frm);
		return (frm.doc.accounts || []).map((d) => {
			const gr = grid && grid.grid_rows_by_docname[d.name];
			return { doc: d, gr, dr: gr ? liveAmount(gr, DR) : flt(d[DR]), cr: gr ? liveAmount(gr, CR) : flt(d[CR]) };
		});
	};
	const sideAt = (list, i) => {
		const l = list[i];
		if (l.dr) return "By";
		if (l.cr) return "To";
		const before = list.slice(0, i).reduce((t, x) => t + x.dr - x.cr, 0);
		return before > 0.005 ? "To" : "By";
	};
	const keyOf = (d) => (d.party ? `${d.party_type}::${d.party}` : d.account ? `Account::${d.account}` : null);

	// ---- current balances ------------------------------------------------------------------------------------------
	const balances = {}; // "Customer::name" -> balance saved in the books (debit positive)
	let asking = null, askTimer = null;
	const fetchMissing = (frm) => {
		const want = [...new Set((frm.doc.accounts || []).map(keyOf).filter((k) => k && !(k in balances)))];
		if (!want.length || asking) return;
		clearTimeout(askTimer);
		askTimer = setTimeout(() => {
			asking = frappe.xcall("sarkarneel531_erp.vibe_parts.journal_ledger.balances", { keys: want, company: frm.doc.company })
				.then((r) => { want.forEach((k) => { balances[k] = r && k in r ? r[k] : null; }); })
				.finally(() => { asking = null; paint(frm); });
		}, 60);
	};
	const money = (v) => `${format_number(Math.abs(v), null, 2)} ${v < 0 ? "Cr" : "Dr"}`;

	// ---- painting By / To and Cur Bal on each line ---------------------------------------------------------------
	const set = (el, text) => { if (el.textContent !== text) el.textContent = text; };
	const paint = (frm) => {
		if (!frm || frm.doctype !== JE) return;
		const list = lines(frm);
		const draft = frm.doc.docstatus === 0;
		list.forEach((l, i) => {
			const col = l.gr && l.gr.columns && l.gr.columns.custom_ledger && l.gr.columns.custom_ledger[0];
			if (!col) return;
			col.classList.add("vibe-je-ledger");
			let side = col.querySelector(":scope > .vibe-je-side");
			if (!side) {
				side = document.createElement("span");
				side.className = "vibe-je-side";
				side.title = __("By = debit, To = credit. Click to change.");
				side.addEventListener("mousedown", (e) => { e.preventDefault(); e.stopPropagation(); flip(frm, l.doc.name); });
				col.prepend(side);
			}
			set(side, __(sideAt(list, i)));
			const key = keyOf(l.doc);
			let bal = col.querySelector(":scope > .vibe-je-bal");
			if (!key || balances[key] === null || (key in balances === false)) {
				if (bal) bal.remove();
				return;
			}
			const mine = draft ? list.filter((x) => keyOf(x.doc) === key).reduce((t, x) => t + x.dr - x.cr, 0) : 0;
			if (!bal) {
				bal = document.createElement("div");
				bal.className = "vibe-je-bal";
				bal.innerHTML = `<span>${__("Cur Bal")}:</span> <b></b>`;
				col.appendChild(bal);
			}
			set(bal.querySelector("b"), money(balances[key] + mine));
		});
		fetchMissing(frm);
	};
	let paintTimer = null;
	const soon = (frm) => { clearTimeout(paintTimer); paintTimer = setTimeout(() => paint(frm), 30); };

	// ---- By / To change ---------------------------------------------------------------------------------------------
	const focusAmount = (frm, cdn, field, tries = 0) => {
		const gr = gridOf(frm).grid_rows_by_docname[cdn];
		const c = gr && gr.on_grid_fields_dict && gr.on_grid_fields_dict[field];
		if (c && c.$input && c.$input.is(":visible")) {
			c.$input.focus();
			setTimeout(() => c.$input.select && c.$input.select(), 0);
		} else if (tries < 40) {
			if (gr && tries === 0) gr.activate();
			setTimeout(() => focusAmount(frm, cdn, field, tries + 1), 25);
		}
	};
	const flip = (frm, cdn, to) => {
		const list = lines(frm);
		const i = list.findIndex((l) => l.doc.name === cdn);
		if (i < 0 || frm.doc.docstatus !== 0) return;
		const now = sideAt(list, i);
		const want = to || (now === "By" ? "To" : "By");
		const amount = list[i].dr || list[i].cr;
		const [from, into] = want === "To" ? [DR, CR] : [CR, DR];
		frappe.model.set_value(DT, cdn, from, 0)
			.then(() => frappe.model.set_value(DT, cdn, into, amount || 0))
			.then(() => { soon(frm); focusAmount(frm, cdn, into); });
	};

	// ---- Enter: the line's own amount only; Accept? when balanced ------------------------------------------------
	window.vibe_skip_box = (rowEl, fieldname) => {
		if (!isJE() || (fieldname !== DR && fieldname !== CR)) return false;
		const list = lines(cur_frm);
		const i = list.findIndex((l) => l.doc.name === rowEl.getAttribute("data-name"));
		if (i < 0) return false;
		return sideAt(list, i) === "By" ? fieldname === CR : fieldname === DR;
	};
	let accepting = false;
	window.vibe_line_end = () => {
		if (!isJE() || accepting || cur_frm.doc.docstatus !== 0) return false;
		const list = lines(cur_frm);
		const dr = list.reduce((t, l) => t + l.dr, 0);
		const cr = list.reduce((t, l) => t + l.cr, 0);
		const named = list.every((l) => (!l.dr && !l.cr) || l.doc.custom_ledger || l.doc.account);
		if (dr <= 0 || Math.abs(dr - cr) > 0.005 || !named) return false;
		accept(cur_frm);
		return true;
	};
	const focusFirstLedger = (tries = 0) => {
		if (!isJE() || !cur_frm.is_new()) {
			if (tries < 80) setTimeout(() => focusFirstLedger(tries + 1), 50);
			return;
		}
		const grid = gridOf(cur_frm);
		if (!(cur_frm.doc.accounts || []).length) grid.add_new_row();
		const gr = grid.grid_rows && grid.grid_rows[0];
		const c = gr && gr.on_grid_fields_dict && gr.on_grid_fields_dict.custom_ledger;
		if (c && c.$input && c.$input.is(":visible")) return c.$input.focus();
		if (gr && tries % 10 === 0) gr.activate();
		if (tries < 80) setTimeout(() => focusFirstLedger(tries + 1), 50);
	};
	const accept = (frm) => {
		accepting = true;
		const canSubmit = !!(frm.perm && frm.perm[0] && frm.perm[0].submit);
		const d = new frappe.ui.Dialog({
			title: __("Accept?"),
			fields: [{ fieldtype: "HTML", options: `<p class="vibe-accept">${canSubmit ? __("Save and post this entry?") : __("Save this entry?")} <span>${__("Enter = Yes, Esc = No")}</span></p>` }],
			primary_action_label: __("Yes"),
			primary_action() {
				d.hide();
				frm.save(canSubmit ? "Submit" : "Save").then(() => {
					if (frm.is_new()) return;
					frappe.show_alert({ message: __("{0} saved", [frm.doc.name]), indicator: "green" }, 4);
					frappe.new_doc(JE);
					focusFirstLedger();
				});
			},
			secondary_action_label: __("No"),
		});
		d.onhide = () => { accepting = false; };
		d.show();
		d.$wrapper.on("keydown", (e) => {
			const k = e.key.toLowerCase();
			if (k === "enter" || k === "y") { e.preventDefault(); e.stopPropagation(); d.get_primary_btn().trigger("click"); }
			else if (k === "n") { e.preventDefault(); d.hide(); }
		});
		setTimeout(() => d.get_primary_btn().focus(), 50);
	};

	// B / D / T / C in an amount box sets the line's side (as in Tally's Dr / Cr column)
	document.addEventListener("keydown", (e) => {
		const t = e.target;
		if (!isJE() || e.ctrlKey || e.metaKey || e.altKey || !t.getAttribute) return;
		const f = t.getAttribute("data-fieldname");
		if (f !== DR && f !== CR) return;
		const k = e.key.toLowerCase();
		const to = { b: "By", d: "By", t: "To", c: "To" }[k];
		if (!to) return;
		e.preventDefault();
		const rowEl = t.closest(".grid-row");
		const cdn = rowEl && rowEl.getAttribute("data-name");
		if (cdn) {
			// what is typed in the box counts
			const gr = gridOf(cur_frm).grid_rows_by_docname[cdn];
			const typed = flt(t.value);
			if (gr && typed) gr.doc[f] = typed;
			flip(cur_frm, cdn, to);
		}
	}, true);
	// Cur Bal follows the amount as it is typed
	document.addEventListener("input", (e) => {
		const f = e.target.getAttribute && e.target.getAttribute("data-fieldname");
		if (isJE() && (f === DR || f === CR) && e.target.closest(".grid-row")) soon(cur_frm);
	}, true);

	// ---- picking a ledger ------------------------------------------------------------------------------------------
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
					frappe.model.set_value(cdt, cdn, "party", r.party || "").then(() => soon(frm));
				});
			});
	};
	document.addEventListener("focusin", (e) => {
		const input = e.target;
		if (!input.getAttribute || input.getAttribute("data-fieldname") !== "custom_ledger" || !isJE()) return;
		const rowEl = input.closest(".grid-row");
		if (rowEl) load(cur_frm).then(() => offer(cur_frm, rowEl.getAttribute("data-name")));
	}, true);
	// the kind of the picked name (a customer and a supplier can share a name)
	document.addEventListener("awesomplete-selectcomplete", (e) => {
		const input = e.target;
		if (!input.getAttribute || input.getAttribute("data-fieldname") !== "custom_ledger" || !isJE()) return;
		const rowEl = input.closest(".grid-row");
		const doc = rowEl && locals[DT] && locals[DT][rowEl.getAttribute("data-name")];
		if (doc && kinds[input.value]) doc.custom_ledger_type = kinds[input.value];
	}, true);

	frappe.ui.form.on(DT, {
		custom_ledger: apply,
		[DR](frm) { soon(frm); },
		[CR](frm) { soon(frm); },
		accounts_add(frm, cdt, cdn) {
			// ERPNext copies the party of the line above onto a new line: here a new line starts with no ledger
			setTimeout(() => {
				const row = locals[cdt] && locals[cdt][cdn];
				if (row && !row.custom_ledger) {
					row.party = row.party_type = row.account = row.account_currency = "";
					const gr = gridOf(frm).grid_rows_by_docname[cdn];
					if (gr) gr.refresh_field && ["party", "party_type", "account"].forEach((f) => gr.refresh_field(f));
				}
				soon(frm);
			}, 0);
		},
		accounts_remove(frm) { soon(frm); },
	});
	frappe.ui.form.on(JE, {
		setup(frm) {
			// the names come from the loaded list: the box keeps a picked name even after the list changes
			const df = frappe.meta.get_docfield(DT, "custom_ledger");
			if (df) df.ignore_validation = 1;
			// a redrawn table gets its By / To and Cur Bal again
			const grid = gridOf(frm);
			if (grid && grid.wrapper && !grid.vibe_watch) {
				grid.vibe_watch = new MutationObserver(() => soon(frm));
				grid.vibe_watch.observe(grid.wrapper[0] || grid.wrapper, { childList: true, subtree: true });
			}
		},
		company(frm) { ledgers = null; load(frm); },
		refresh(frm) {
			load(frm);
			const df = frappe.meta.get_docfield(DT, "custom_ledger");
			if (df) df.ignore_validation = 1;
			// balances are read again each time the form opens or is saved
			Object.keys(balances).forEach((k) => delete balances[k]);
			// lines made before the Ledger box show their party or account in it
			(frm.doc.accounts || []).forEach((r) => {
				if (!r.custom_ledger && (r.party || r.account)) { r.custom_ledger = r.party || r.account; r.custom_ledger_type = r.party ? r.party_type : "Account"; }
			});
			frm.refresh_field("accounts");
			soon(frm);
		},
	});

	const css = document.createElement("style");
	css.textContent = `
		.form-grid .grid-row .data-row > .col.vibe-je-ledger { position: relative; padding-left: 30px !important; }
		.vibe-je-side { position: absolute; left: 8px; top: 12px; z-index: 2; font-size: 11.5px; font-weight: 600; color: #3a6ea5; cursor: pointer; user-select: none; }
		.form-grid .grid-row .data-row:has(.vibe-je-bal) { height: auto !important; }
		.form-grid .grid-row .data-row:has(.vibe-je-bal) > .col { height: auto !important; min-height: 43px; }
		.vibe-je-bal { padding: 0 8px 5px; font-size: 11.5px; font-style: italic; color: #6b7a90; white-space: nowrap; }
		.vibe-je-bal b { font-weight: 600; color: #4a5565; }
		.awesomplete > ul.vibe-ledger-list { min-width: 420px !important; max-height: 420px; overflow-y: auto; }
		.vibe-ledger-list li p { display: flex; align-items: baseline; gap: 12px; margin: 0; }
		.vibe-ledger-list li strong { font-weight: 500; flex: 1; }
		.vibe-ledger-list mark.vibe-hit { background: transparent; color: #2e64a3; font-weight: 700; padding: 0; }
		.vibe-ledger-kind { font-size: 11px; color: #8a94a3; }
		.vibe-accept span { display: block; margin-top: 6px; font-size: 12px; color: #6b7a90; }
	`;
	document.head.appendChild(css);
})();
