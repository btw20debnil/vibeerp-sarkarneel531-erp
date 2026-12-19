// Sales Invoice: a Fast Entry screen for the items, the way Tally does it, with the same keys as the item table:
//   Enter      next column (Item, Qty, Rate); after Rate, the next line (added if needed); Enter on an empty Item box adds all
//   Backspace  previous column / previous line, it never erases. Shift+Backspace erases a letter.
//   "Billed as" is shown and can be clicked into; Enter and Backspace pass over it.
//   Moving into a filled box and typing replaces the value; a second click in the box edits it.
// The item search is the one of the item box: capitals, spaces and special characters are ignored, and every matching other
// name (alias) is its own line; picking an alias line puts that name in "Billed as". It runs in the browser on a list loaded once
// when the screen opens, so typing never waits for the server. "Add to invoice" puts the lines into the real Sales Invoice,
// which runs all its usual checks.
(function () {
	const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
	const idle = async () => {
		await sleep(40);
		let calm = 0;
		for (let i = 0; i < 300 && calm < 4; i++) {
			calm = frappe.request && frappe.request.ajax_count > 0 ? 0 : calm + 1;
			await sleep(30);
		}
	};
	const esc = (s) => frappe.utils.escape_html(String(s == null ? "" : s));
	const norm = (s) => (s || "").toLowerCase().replace(/[^0-9a-z\u0080-\uffff]+/g, "");
	const money = (n) => format_currency(n, frappe.defaults.get_default("currency") || "INR");
	const MAX_LINES = 14;

	function open_screen(frm) {
		if (!frm.doc.customer) {
			frappe.msgprint(__("Choose the customer first."));
			return;
		}
		const d = new frappe.ui.Dialog({
			title: __("Fast Entry"),
			size: "extra-large",
			fields: [{ fieldtype: "HTML", fieldname: "body" }],
			primary_action_label: __("Add to invoice"),
			primary_action: () => add_to_invoice(),
		});
		const $b = d.fields_dict.body.$wrapper;
		$b.html(`
			<style>
				.fe-wrap{font-size:13px}
				.fe-hint{color:var(--text-muted);margin-bottom:8px}
				.fe-table{width:100%;border-collapse:collapse}
				.fe-table th{font-weight:600;color:var(--text-muted);text-align:left;padding:4px 6px;border-bottom:1px solid var(--border-color)}
				.fe-table td{padding:3px 6px;position:relative}
				.fe-table input{width:100%;padding:5px 7px;border:1px solid var(--border-color);border-radius:6px;background:var(--control-bg)}
				.fe-table input:focus{outline:2px solid var(--primary);outline-offset:-1px}
				.fe-num{text-align:right}
				.fe-amt{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
				.fe-list{position:absolute;z-index:1060;left:6px;min-width:100%;top:100%;background:var(--card-bg);border:1px solid var(--border-color);border-radius:6px;box-shadow:var(--shadow-md);max-height:280px;overflow:auto}
				.fe-list div{padding:5px 8px;cursor:pointer;white-space:nowrap}
				.fe-list div.on{background:var(--control-bg);font-weight:600}
				.fe-list small{color:var(--text-muted);font-weight:400}
				.fe-total{text-align:right;font-size:15px;font-weight:600;margin-top:10px}
				.fe-msg{color:var(--red-500);min-height:18px;margin-top:6px}
			</style>
			<div class="fe-wrap">
				<div class="fe-hint">${__("Type the name, Enter. Qty, Enter. Rate, Enter. Backspace goes back a box. Enter on an empty Item box adds everything to the invoice.")}</div>
				<table class="fe-table"><thead><tr><th style="width:34px">#</th><th>${__("Item")}</th><th style="width:22%">${__("Billed as")}</th><th style="width:90px">${__("Qty")}</th><th style="width:110px">${__("Rate")}</th><th style="width:130px" class="fe-amt">${__("Amount")}</th></tr></thead><tbody></tbody></table>
				<div class="fe-total"></div><div class="fe-msg"></div>
			</div>`);
		const $tbody = $b.find("tbody");
		const $msg = $b.find(".fe-msg");
		let items = [];
		let busy = false;

		frappe.call({
			method: "sarkarneel531_erp.vibe_parts.fast_entry.data",
			type: "GET",
			args: { customer: frm.doc.customer },
			freeze: true,
			freeze_message: __("Loading items..."),
			callback(r) {
				items = (r.message || []).map((it) => ({ ...it, nc: norm(it.c), nn: norm(it.n), na: (it.a || []).map((a) => [a, norm(a)]) }));
				if (!$tbody.children().length) add_row();
				// the box can only take the cursor once the dialog has finished opening
				const start = () => $tbody.find(".fe-item").first().trigger("focus");
				setTimeout(start, 350);
				setTimeout(start, 800);
			},
		});

		// at once, so keys typed ahead land in the right box
		const focus = ($el) => { const el = $el[0]; if (el) { el.focus(); el.select(); } };
		const note = (t) => $msg.text(t || "");

		// Lines for what was typed: main names first, then each matching other name as its own line.
		function find(text) {
			const q = norm(text);
			if (!q) return [];
			const mains = [], others = [];
			for (const it of items) {
				if (it.nn.includes(q) || it.nc.includes(q)) mains.push([it.nn.startsWith(q) ? 0 : 1, it.n.length, it]);
				for (const [alias, na] of it.na) if (na.includes(q)) others.push([na.startsWith(q) ? 0 : 1, alias.length, { item: it, alias }]);
				if (mains.length > 600 && others.length > 600) break;
			}
			const by = (a, b) => a[0] - b[0] || a[1] - b[1];
			mains.sort(by);
			others.sort(by);
			return [
				...mains.map((m) => ({ it: m[2], alias: "" })),
				...others.map((o) => ({ it: o[2].item, alias: o[2].alias })),
			].slice(0, MAX_LINES);
		}

		function add_row() {
			const n = $tbody.children().length + 1;
			const $tr = $(`<tr><td>${n}</td>
				<td><input class="fe-item" autocomplete="off" placeholder="${__("Item")}"><div class="fe-list" hidden></div></td>
				<td><input class="fe-billed" autocomplete="off"></td>
				<td><input class="fe-qty fe-num" inputmode="decimal" autocomplete="off"></td>
				<td><input class="fe-rate fe-num" inputmode="decimal" autocomplete="off"></td>
				<td class="fe-amt"></td></tr>`);
			$tr.data("pick", null);
			$tbody.append($tr);
			wire($tr);
			return $tr;
		}

		function recalc() {
			let total = 0;
			$tbody.children().each(function () {
				const $tr = $(this);
				const amount = flt($tr.find(".fe-qty").val()) * flt($tr.find(".fe-rate").val());
				$tr.find(".fe-amt").text($tr.data("pick") ? money(amount) : "");
				if ($tr.data("pick")) total += amount;
			});
			$b.find(".fe-total").text(__("Total") + ": " + money(total));
		}

		// the boxes Enter and Backspace walk through ("Billed as" is passed over)
		const walk = ($tr) => [$tr.find(".fe-item"), $tr.find(".fe-qty"), $tr.find(".fe-rate")];
		function go_back($el) {
			const $tr = $el.closest("tr");
			const boxes = walk($tr);
			const i = boxes.findIndex(($x) => $x[0] === $el[0] || ($el.hasClass("fe-billed") && $x.hasClass("fe-item")));
			if (i > 0) return focus(boxes[i - 1]);
			const $prev = $tr.prev();
			if ($prev.length) focus($prev.find(".fe-rate"));
		}

		function wire($tr) {
			const $item = $tr.find(".fe-item"), $billed = $tr.find(".fe-billed"), $qty = $tr.find(".fe-qty"), $rate = $tr.find(".fe-rate"), $list = $tr.find(".fe-list");
			let shown = [], at = 0;

			const draw = () => {
				$list.empty();
				shown.forEach((s, i) => $list.append($(`<div class="${i === at ? "on" : ""}" data-i="${i}">${esc(s.alias || s.it.n)}${s.alias ? ` <small>${esc(s.it.n)}</small>` : ""}${s.it.r ? ` <small>· ${esc(s.it.r)}</small>` : ""}</div>`)));
				$list.prop("hidden", !shown.length);
			};
			const pick = (s) => {
				$tr.data("pick", s.it);
				$item.val(s.alias || s.it.n);
				$billed.val(s.alias || s.it.n);
				$rate.val(s.it.r || "");
				shown = [];
				draw();
				note("");
				recalc();
				focus($qty);
			};
			$item.on("input", () => {
				$tr.data("pick", null);
				shown = find($item.val());
				at = 0;
				draw();
				recalc();
			});
			$list.on("mousedown", "div", (e) => { e.preventDefault(); pick(shown[+e.currentTarget.dataset.i]); });
			$item.on("blur", () => setTimeout(() => $list.prop("hidden", true), 120));
			$qty.on("input", recalc);
			$rate.on("input", recalc);

			$tr.on("keydown", "input", (e) => {
				const $el = $(e.currentTarget);
				if (e.ctrlKey || e.altKey || e.metaKey) return;
				if (e.key === "Backspace" && !e.shiftKey) { // goes back, never erases
					e.preventDefault();
					e.stopPropagation();
					return go_back($el);
				}
				if ($el.hasClass("fe-item") && (e.key === "ArrowDown" || e.key === "ArrowUp") && shown.length) {
					e.preventDefault();
					at = (at + (e.key === "ArrowDown" ? 1 : shown.length - 1)) % shown.length;
					return draw();
				}
				if (e.key !== "Enter") return;
				e.preventDefault();
				e.stopPropagation();
				if ($el.hasClass("fe-item")) {
					if (shown.length) return pick(shown[at]);
					if ($tr.data("pick")) return focus($qty);
					if (!$item.val().trim()) return add_to_invoice(); // empty Item box: finished
					note(__("Nothing matches {0}", [$item.val()]));
				} else if ($el.hasClass("fe-billed")) {
					focus($qty);
				} else if ($el.hasClass("fe-qty")) {
					if (!$qty.val().trim()) $qty.val(1);
					recalc();
					focus($rate);
				} else if ($el.hasClass("fe-rate")) {
					recalc();
					focus(($tr.next().length ? $tr.next() : add_row()).find(".fe-item"));
				}
			});
			// the first click in a box selects its value; a second click edits it
			let first = false;
			$tr.on("mousedown", "input", (e) => { first = document.activeElement !== e.currentTarget; });
			$tr.on("mouseup", "input", (e) => { if (first) { e.preventDefault(); e.currentTarget.select(); } first = false; });
		}

		async function add_to_invoice() {
			if (busy) return;
			const rows = [];
			$tbody.children().each(function () {
				const pick = $(this).data("pick");
				if (pick) {
					rows.push({
						code: pick.c,
						billed: ($(this).find(".fe-billed").val() || "").trim(),
						qty: flt($(this).find(".fe-qty").val()) || 1,
						rate: flt($(this).find(".fe-rate").val()),
					});
				}
			});
			if (!rows.length) return note(__("Nothing to add yet."));
			busy = true;
			d.get_primary_btn().prop("disabled", true);
			frm.__fast_adding = true;
			const has_billed = frappe.meta.has_field("Sales Invoice Item", "custom_billed_as");
			try {
				// all lines go in together, one step at a time (item, then qty, then rate, then "Billed as"), so the
				// server's answers for every line arrive in one wait, not one wait per line
				const lines = rows.map((r) => {
					let line = (frm.doc.items || []).find((x) => !x.item_code && !rows.some((o) => o.line === x.name));
					if (!line) line = frm.add_child("items");
					r.line = line.name;
					if (has_billed && r.billed) {
						// tells "Billed as" this line is named already, so it is not replaced by the main name
						window.vibe_billed_done = window.vibe_billed_done || {};
						window.vibe_billed_done[line.name] = r.code;
					}
					return line;
				});
				if (has_billed) window.vibe_item_typed = "";
				const step = async (label, field, value) => {
					d.get_primary_btn().text(label);
					await Promise.all(rows.map((r, i) => {
						const v = value(r);
						return v === undefined ? null : frappe.model.set_value(lines[i].doctype, r.line, field, v);
					}));
					await idle();
				};
				await step(__("Adding items..."), "item_code", (r) => r.code);
				await step(__("Adding quantities..."), "qty", (r) => r.qty);
				await step(__("Adding rates..."), "rate", (r) => r.rate);
				if (has_billed) {
					await step(__("Adding names..."), "custom_billed_as", (r) =>
						r.billed && locals["Sales Invoice Item"][r.line].custom_billed_as !== r.billed ? r.billed : undefined);
				}
				frm.refresh_field("items");
				d.hide();
				frappe.show_alert({ message: __("{0} lines added. Save the invoice when ready.", [rows.length]), indicator: "green" });
			} catch (err) {
				console.error(err);
				note(__("Could not add the lines: {0}", [String((err && err.message) || err)]));
				d.get_primary_btn().prop("disabled", false).text(__("Add to invoice"));
			} finally {
				frm.__fast_adding = false;
				busy = false;
			}
		}

		d.$wrapper.on("shown.bs.modal", () => $tbody.find(".fe-item").first().trigger("focus"));
		d.show();
	}

	frappe.ui.form.on("Sales Invoice", {
		refresh(frm) {
			if (frm.doc.docstatus !== 0) return;
			frm.add_custom_button(__("Fast Entry"), () => open_screen(frm));
		},
	});
})();
