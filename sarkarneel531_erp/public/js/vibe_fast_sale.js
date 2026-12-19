// Fast Sale / Fast Order / Fast Purchase / Fast Purchase Order: the page where an entry is made, the way Tally does it. It makes an ordinary draft,
// so every check runs as on the form. For store logins the Sales Invoice form is hidden: its sidebar entry is removed and a blank
// new invoice goes to this page. The Administrator keeps the normal form.
//
// Keys (the same as on the item table of the invoice):
//   Enter      next box (Item, Qty, Rate); after Rate, the next line. Enter on an empty Item box moves to "Add invoice".
//   Backspace  erases letters while you are typing in a box (or after a second click into its text);
//              on a box you just moved into, or after picking from the list, it goes back a box and never erases.
//   Shift+Backspace always erases a letter. Ctrl+Enter adds the invoice.
// The item search is the one of the item box: capitals, spaces and special characters are ignored, each matching other name
// (alias) is its own line, and picking one puts that name in "Billed as". It runs in the browser on a list loaded once.
(function () {
	if (window.vibe_fast_sale) return;
	window.vibe_fast_sale = true;

	const esc = (s) => frappe.utils.escape_html(String(s == null ? "" : s));
	const norm = (s) => (s || "").toLowerCase().replace(/[^0-9a-z\u0080-\uffff]+/g, "");
	const money = (n) => format_currency(n, frappe.defaults.get_default("currency") || "INR");
	const MAX_LINES = 14;

	// the two screens: the same page, for a Sales Invoice and for a Sales Order
	const KINDS = {
		"fast-sale": { doctype: "Sales Invoice", slug: "sales-invoice", route: "fast-sale", title: "Fast Sale", add: "Add invoice", fresh: "New sale (Fast Sale)",
			party: "customer", partyDoctype: "Customer", partyLabel: "Customer", hide: true, order: ["sales_order", "so_detail"] },
		"fast-order": { doctype: "Sales Order", slug: "sales-order", route: "fast-order", title: "Fast Order", add: "Add order", fresh: "New order (Fast Order)",
			party: "customer", partyDoctype: "Customer", partyLabel: "Customer", hide: true },
		// purchases keep their list in the sidebar (the Purchase Invoice list has Accept from Store and Pay Supplier)
		"fast-purchase": { doctype: "Purchase Invoice", slug: "purchase-invoice", route: "fast-purchase", title: "Fast Purchase", add: "Add purchase invoice", fresh: "New purchase (Fast Purchase)",
			party: "supplier", partyDoctype: "Supplier", partyLabel: "Supplier", hide: false, order: ["purchase_order", "po_detail"] },
		"fast-purchase-order": { doctype: "Purchase Order", slug: "purchase-order", route: "fast-purchase-order", title: "Fast Purchase Order", add: "Add purchase order", fresh: "New purchase order (Fast Purchase Order)",
			party: "supplier", partyDoctype: "Supplier", partyLabel: "Supplier", hide: false },
	};
	Object.values(KINDS).forEach((cfg) => {
		frappe.standard_pages[cfg.route] = function () {
			const wrapper = frappe.container.add_page(cfg.route);
			const page = frappe.ui.make_app_page({ parent: wrapper, title: __(cfg.title), single_column: true });
			const $root = $(`<div class="fs-wrap"></div>`).appendTo(page.main);
			build($root, cfg);
		};
	});

	function build($root, cfg) {
		$root.html(`
			<style>
				.fs-wrap{font-size:13px;max-width:1100px}
				.fs-top{display:flex;gap:16px;align-items:flex-end;margin-bottom:6px}
				.fs-top .frappe-control{margin-bottom:0;min-width:320px}
				.fs-hint{color:var(--text-muted);margin:4px 0 10px}
				.fs-table{width:100%;border-collapse:collapse}
				.fs-table th{font-weight:600;color:var(--text-muted);text-align:left;padding:4px 6px;border-bottom:1px solid var(--border-color)}
				.fs-table td{padding:3px 6px;position:relative}
				.fs-table input{width:100%;padding:5px 7px;border:1px solid var(--border-color);border-radius:6px;background:var(--control-bg)}
				.fs-table input:focus{outline:2px solid var(--primary);outline-offset:-1px}
				.fs-num{text-align:right}
				.fs-amt{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
				.fs-list{position:absolute;z-index:1060;left:6px;min-width:100%;top:100%;background:var(--card-bg);border:1px solid var(--border-color);border-radius:6px;box-shadow:var(--shadow-md);max-height:280px;overflow:auto}
				.fs-list div{padding:5px 8px;cursor:pointer;white-space:nowrap}
				.fs-list div.on{background:var(--control-bg);font-weight:600}
				.fs-list small{color:var(--text-muted);font-weight:400}
				.fs-bottom{display:flex;justify-content:space-between;align-items:center;margin-top:12px}
				.fs-total{font-size:16px;font-weight:600}
				.fs-msg{color:var(--red-500);min-height:18px;margin-top:6px}
				.fs-done{padding:28px;text-align:center;border:1px solid var(--border-color);border-radius:10px;background:var(--card-bg)}
				.fs-drafts{margin-top:22px}
				.fs-drafts h5{margin:0 0 6px}
				.fs-drafts .fs-d{display:flex;justify-content:space-between;padding:7px 10px;border:1px solid var(--border-color);border-radius:6px;margin-bottom:4px;cursor:pointer}
				.fs-drafts .fs-d:hover,.fs-drafts .fs-d.on{background:var(--control-bg)}
				.fs-done h3{margin:0 0 6px}
				.fs-done .btn{margin:12px 6px 0}
			</style>
			<div class="fs-main">
				<div class="fs-top"><div class="fs-customer"></div></div>
				<div class="fs-hint">${__("Choose the {0}, then type the item name, Enter. Qty, Enter. Rate, Enter. Enter on an empty Item box goes to the save button, which saves a draft (Ctrl+Enter saves it from anywhere).", [__(cfg.partyLabel).toLowerCase()])}</div>
				<table class="fs-table"><thead><tr><th style="width:34px">#</th><th>${__("Item")}</th><th style="width:22%">${__("Billed as")}</th><th style="width:90px">${__("Qty")}</th><th style="width:110px">${__("Rate")}</th><th style="width:130px" class="fs-amt">${__("Amount")}</th></tr></thead><tbody></tbody></table>
				<div class="fs-bottom"><div class="fs-total"></div><div><button class="btn btn-default btn-sm fs-clear">${__("Clear")}</button> <button class="btn btn-default fs-submit" hidden>${__("Save & submit")}</button> <button class="btn btn-primary fs-add">${__(cfg.add)}</button></div></div>
				<div class="fs-msg"></div>
				<div class="fs-edit-note text-muted" hidden></div>
			</div>
			<div class="fs-done" hidden></div>`);
		const $main = $root.find(".fs-main"), $done = $root.find(".fs-done"), $tbody = $root.find("tbody"), $msg = $root.find(".fs-msg");
		const $add = $root.find(".fs-add");
		let items = [];
		let loaded_for = null;
		let busy = false;
		let editing = null; // the box whose text the user is working on: Backspace erases there

		const customer = frappe.ui.form.make_control({
			parent: $root.find(".fs-customer"),
			df: {
				fieldtype: "Link",
				options: cfg.partyDoctype,
				fieldname: cfg.party,
				label: __(cfg.partyLabel),
				reqd: 1,
				change: () => {
					const c = customer.get_value();
					if (c) load(c);
				},
			},
			render_input: true,
		});

		const focus = ($el) => { const el = $el[0]; if (el) { el.focus(); el.select && el.select(); } };
		const note = (t) => $msg.text(t || "");

		function load(c) {
			if (loaded_for === c) return focus($tbody.find(".fs-item").first());
			loaded_for = c;
			frappe.call({
				method: "sarkarneel531_erp.vibe_parts.fast_entry.data",
				type: "GET",
				args: { party: c, doctype: cfg.doctype },
				freeze: true,
				freeze_message: __("Loading items..."),
				callback(r) {
					items = (r.message || []).map((it) => ({ ...it, nc: norm(it.c), nn: norm(it.n), na: (it.a || []).map((a) => [a, norm(a)]) }));
					// a party chosen after lines were typed: their rates change, the lines stay
					if (!$tbody.children().length) add_row();
					setTimeout(() => focus($tbody.find(".fs-item").first()), 150);
				},
			});
		}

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
			return [...mains.map((m) => ({ it: m[2], alias: "" })), ...others.map((o) => ({ it: o[2].item, alias: o[2].alias }))].slice(0, MAX_LINES);
		}

		function add_row() {
			const n = $tbody.children().length + 1;
			const $tr = $(`<tr><td>${n}</td>
				<td><input class="fs-item" autocomplete="off" placeholder="${__("Item")}"><div class="fs-list" hidden></div></td>
				<td><input class="fs-billed" autocomplete="off"></td>
				<td><input class="fs-qty fs-num" inputmode="decimal" autocomplete="off"></td>
				<td><input class="fs-rate fs-num" inputmode="decimal" autocomplete="off"></td>
				<td class="fs-amt"></td></tr>`);
			$tr.data("pick", null);
			$tbody.append($tr);
			wire($tr);
			return $tr;
		}

		function recalc() {
			let total = 0;
			$tbody.children().each(function () {
				const $tr = $(this);
				const amount = flt($tr.find(".fs-qty").val()) * flt($tr.find(".fs-rate").val());
				$tr.find(".fs-amt").text($tr.data("pick") ? money(amount) : "");
				if ($tr.data("pick")) total += amount;
			});
			$root.find(".fs-total").text(__("Total") + ": " + money(total));
		}

		// the boxes Enter and Backspace walk through ("Billed as" is passed over)
		const walk = ($tr) => [$tr.find(".fs-item"), $tr.find(".fs-qty"), $tr.find(".fs-rate")];
		function go_back($el) {
			const $tr = $el.closest("tr");
			const boxes = walk($tr);
			const i = boxes.findIndex(($x) => $x[0] === $el[0] || ($el.hasClass("fs-billed") && $x.hasClass("fs-item")));
			if (i > 0) return focus(boxes[i - 1]);
			const $prev = $tr.prev();
			if ($prev.length) return focus($prev.find(".fs-rate"));
			customer.$input && focus(customer.$input); // the very first box: back to the customer
		}

		// what a click or typing means for Backspace (as on the item table)
		$root.on("focusin", "input", () => (editing = null));
		$root.on("input", "input.fs-item, input.fs-qty, input.fs-rate, input.fs-billed", (e) => (editing = e.currentTarget));

		function wire($tr) {
			const $item = $tr.find(".fs-item"), $billed = $tr.find(".fs-billed"), $qty = $tr.find(".fs-qty"), $rate = $tr.find(".fs-rate"), $list = $tr.find(".fs-list");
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
				if (e.ctrlKey && e.key === "Enter") { e.preventDefault(); return save(false); }
				if (e.ctrlKey || e.altKey || e.metaKey) return;
				if (e.key === "Backspace" && !e.shiftKey) {
					if (editing === e.currentTarget) return; // working on the text: erase as usual
					e.preventDefault();
					e.stopPropagation();
					return go_back($el);
				}
				if ($el.hasClass("fs-item") && (e.key === "ArrowDown" || e.key === "ArrowUp") && shown.length) {
					e.preventDefault();
					at = (at + (e.key === "ArrowDown" ? 1 : shown.length - 1)) % shown.length;
					return draw();
				}
				// arrow keys walk the boxes: Left/Right along the line (at the edge of the text), Up/Down along the column
				if (e.key.startsWith("Arrow") && !e.shiftKey) {
					const el = e.currentTarget, len = el.value.length;
					const all = el.selectionStart === 0 && el.selectionEnd === len;
					const cols = ["fs-item", "fs-billed", "fs-qty", "fs-rate"];
					const ci = cols.findIndex((c) => $el.hasClass(c));
					let $to = null;
					if (e.key === "ArrowLeft" && (all || (el.selectionStart === 0 && el.selectionEnd === 0))) {
						$to = ci > 0 ? $tr.find("." + cols[ci - 1]) : $tr.prev().find(".fs-rate");
					} else if (e.key === "ArrowRight" && (all || (el.selectionStart === len && el.selectionEnd === len))) {
						$to = ci < cols.length - 1 ? $tr.find("." + cols[ci + 1]) : $tr.next().find(".fs-item");
					} else if (e.key === "ArrowUp") {
						$to = $tr.prev().find("." + cols[ci]);
					} else if (e.key === "ArrowDown") {
						$to = $tr.next().find("." + cols[ci]);
					}
					if ($to && $to.length) { e.preventDefault(); e.stopPropagation(); editing = null; return focus($to); }
					if (e.key === "ArrowUp" || e.key === "ArrowDown") e.preventDefault();
					return;
				}
				if (e.key !== "Enter") return;
				e.preventDefault();
				e.stopPropagation();
				if ($el.hasClass("fs-item")) {
					if (shown.length) { editing = null; return pick(shown[at]); }
					if ($tr.data("pick")) return focus($qty);
					if (!$item.val().trim()) return $add.trigger("focus"); // empty Item box: finished, on to Add invoice
					note(__("Nothing matches {0}", [$item.val()]));
				} else if ($el.hasClass("fs-billed")) {
					focus($qty);
				} else if ($el.hasClass("fs-qty")) {
					if (!$qty.val().trim()) $qty.val(1);
					recalc();
					focus($rate);
				} else if ($el.hasClass("fs-rate")) {
					recalc();
					focus(($tr.next().length ? $tr.next() : add_row()).find(".fs-item"));
				}
			});
			// the first click in a box selects its value; a second click edits it
			let first = false;
			$tr.on("mousedown", "input", (e) => {
				first = document.activeElement !== e.currentTarget;
				if (!first) editing = e.currentTarget;
			});
			$tr.on("mouseup", "input", (e) => { if (first) { e.preventDefault(); e.currentTarget.select(); } first = false; });
		}

		let draft = null; // the draft Sales Invoice being edited (null: a new sale)
		const $submit = $root.find(".fs-submit"), $note = $root.find(".fs-edit-note");

		function collect() {
			const c = customer.get_value();
			if (!c) { note(__("Choose the {0} first.", [__(cfg.partyLabel).toLowerCase()])); customer.$input && focus(customer.$input); return null; }
			const lines = [];
			$tbody.children().each(function () {
				const pick = $(this).data("pick");
				if (pick) {
					lines.push({
						code: pick.c,
						billed: ($(this).find(".fs-billed").val() || "").trim(),
						qty: flt($(this).find(".fs-qty").val()) || 1,
						rate: flt($(this).find(".fs-rate").val()),
						...($(this).data("link") || {}),
					});
				}
			});
			if (!lines.length) { note(__("Nothing to add yet.")); return null; }
			return { c, lines };
		}

		function mode() {
			$add.text(draft ? __("Save changes") : __(cfg.add));
			$submit.prop("hidden", true); // submitting is done on the form
			$note.prop("hidden", !draft).text(draft ? __("Editing draft {0}. Save changes keeps it as a draft and opens the form, where you submit it.", [draft]) : "");
			$root.find(".fs-d").each(function () { $(this).toggleClass("on", $(this).data("name") === draft); });
		}

		// save the draft (a new one, or the one being edited); then, when asked, submit it
		async function save(and_submit) {
			if (busy) return;
			const got = collect();
			if (!got) return;
			busy = true;
			$add.prop("disabled", true); $submit.prop("disabled", true);
			try {
				let r = await frappe.call({
					method: "sarkarneel531_erp.vibe_parts.fast_entry.save_sale",
					type: "POST",
					args: { party: got.c, lines: JSON.stringify(got.lines), name: draft || "", doctype: cfg.doctype },
				});
				let res = r.message;
				if (and_submit) {
					r = await frappe.call({ method: "sarkarneel531_erp.vibe_parts.fast_entry.submit_sale", type: "POST", args: { name: res.name, doctype: cfg.doctype } });
					res = r.message;
				}
				if (!and_submit) { reset_quiet(); return frappe.set_route("Form", cfg.doctype, res.name); }
				show_done(res);
			} catch (err) {
				note(__("Not saved. See the message on the screen."));
			} finally {
				busy = false;
				$add.prop("disabled", false); $submit.prop("disabled", false);
			}
		}

		function show_done(res) {
			const submitted = res.docstatus === 1;
			$main.prop("hidden", true);
			$done.prop("hidden", false).html(`
				<h3>${submitted ? __("{0} submitted", [esc(res.name)]) : __("Draft {0} saved", [esc(res.name)])}</h3>
				<div class="text-muted">${esc(res.party || customer.get_value())} · ${money(res.grand_total)}</div>
				${submitted ? "" : `<button class="btn btn-default fs-edit">${__("Edit")}</button> <button class="btn btn-default fs-sub">${__("Submit")}</button>`}
				<button class="btn btn-default fs-print">${__("Print")}</button>
				<button class="btn btn-primary fs-new">${__("New")}</button>`);
			$done.find(".fs-print").on("click", () => window.open(`/printview?doctype=${encodeURIComponent(cfg.doctype)}&name=${encodeURIComponent(res.name)}&trigger_print=1`));
			$done.find(".fs-edit").on("click", () => open_draft(res.name));
			$done.find(".fs-sub").on("click", async () => {
				$done.find(".fs-sub").prop("disabled", true);
				try {
					const r = await frappe.call({ method: "sarkarneel531_erp.vibe_parts.fast_entry.submit_sale", type: "POST", args: { name: res.name, doctype: cfg.doctype } });
					show_done(r.message);
				} catch (e) { $done.find(".fs-sub").prop("disabled", false); }
			});
			$done.find(".fs-new").on("click", reset).trigger("focus");
			list_drafts();
		}

		const list_drafts = () => {};

		// bring a saved draft into the table to edit it
		async function open_draft(name) {
			const r = await frappe.call({ method: "sarkarneel531_erp.vibe_parts.fast_entry.load_draft", type: "GET", args: { name, doctype: cfg.doctype }, freeze: true });
			const d = r.message;
			$done.prop("hidden", true).empty();
			$main.prop("hidden", false);
			$tbody.empty();
			d.lines.forEach((l) => {
				const $tr = add_row();
				$tr.data("pick", { c: l.code, n: l.item_name });
				$tr.find(".fs-item").val(l.item_name || l.code);
				$tr.find(".fs-billed").val(l.billed);
				$tr.find(".fs-qty").val(l.qty);
				$tr.find(".fs-rate").val(l.rate);
			});
			add_row();
			draft = d.name;
			loaded_for = null;
			await customer.set_value(d.party);
			draft = d.name;
			recalc();
			mode();
			note("");
			setTimeout(() => focus($tbody.find(".fs-item").last()), 250);
		}

		// an invoice made from a Sales Order: its lines come in here, the order link kept on each
		function apply_prefill() {
			const pf = window.vibe_fast_prefill;
			if (!pf || pf.doctype !== cfg.doctype) return;
			window.vibe_fast_prefill = null;
			draft = null;
			$done.prop("hidden", true).empty();
			$main.prop("hidden", false);
			$tbody.empty();
			pf.lines.forEach((l) => {
				const $tr = add_row();
				$tr.data("pick", { c: l.code, n: l.item_name });
				$tr.data("link", { order: l.order, order_detail: l.order_detail });
				$tr.find(".fs-item").val(l.item_name || l.code);
				$tr.find(".fs-billed").val(l.billed || "");
				$tr.find(".fs-qty").val(l.qty);
				$tr.find(".fs-rate").val(l.rate);
			});
			add_row();
			loaded_for = null;
			customer.set_value(pf.party);
			recalc();
			mode();
			note("");
		}

		function reset_quiet() {
			draft = null;
			$done.prop("hidden", true).empty();
			$main.prop("hidden", false);
			$tbody.empty();
			customer.set_value("");
			loaded_for = null;
			add_row();
			recalc();
			note("");
			mode();
		}

		function reset() {
			draft = null;
			$done.prop("hidden", true).empty();
			$main.prop("hidden", false);
			$tbody.empty();
			customer.set_value("");
			loaded_for = null;
			add_row();
			recalc();
			note("");
			mode();
			list_drafts();
			setTimeout(() => customer.$input && focus(customer.$input), 100);
		}

		$add.on("click", () => save(false));
		$submit.on("click", () => save(true));
		list_drafts();
		$root.find(".fs-clear").on("click", reset);
		$root.on("keydown", (e) => { if (e.ctrlKey && e.key === "Enter") { e.preventDefault(); save(false); } });
		recalc();
		setTimeout(() => customer.$input && focus(customer.$input), 300);
		const apply_edit = () => {
			const n = window.vibe_fast_edit;
			if (n && n.doctype === cfg.doctype) { window.vibe_fast_edit = null; open_draft(n.name); }
		};
		apply_prefill();
		apply_edit();
		$root.closest(".page-container").on("show", () => {
			apply_prefill();
			apply_edit();
			if ($main.prop("hidden")) return;
			list_drafts();
			setTimeout(() => customer.$input && focus(customer.$input), 150);
		});
	}

	// ---- store logins: the Sales Invoice and Sales Order forms are hidden for new entries; Fast Sale / Fast Order take their place ----
	{
		const store = frappe.session.user !== "Administrator"; // the Administrator keeps the normal forms, and gets the links too
		const kinds = Object.values(KINDS);
		const hide = () => {
			const sel = kinds.filter((k) => k.hide).map((k) => `a[href*="${k.slug}"]`).flatMap((x) => [`.body-sidebar ${x}`, `.desk-sidebar ${x}`, `.layout-side-section ${x}`, `.shortcut-widget-box ${x}`]).join(", ");
			if (store) document.querySelectorAll(sel).forEach((a) => {
				if (a.closest(".vibe-fast-link")) return;
				const box = a.closest(".sidebar-item-container, .sidebar-child-item, .shortcut-widget-box, li") || a;
				box.style.display = "none";
			});
			const side = document.querySelector(".body-sidebar .sidebar-items, .body-sidebar, .desk-sidebar");
			if (!side) return;
			[...kinds].reverse().forEach((k) => {
				if (side.querySelector(`.vibe-fast-link[data-route="${k.route}"]`)) return;
				const first = [...side.querySelectorAll(".sidebar-item-container")].find((n) => n.style.display !== "none" && !n.classList.contains("vibe-fast-link"))
					|| side.querySelector(".vibe-fast-link");
				if (!first || !first.parentElement) return;
				const li = first.cloneNode(true);
				li.classList.add("vibe-fast-link");
				li.dataset.route = k.route;
				li.removeAttribute("item-name");
				li.querySelectorAll(".sidebar-child-item, .drop-icon, .sidebar-item-control").forEach((n) => n.remove());
				const a = li.querySelector("a");
				const label = li.querySelector(".sidebar-item-label");
				if (a && label) {
					a.setAttribute("href", "/desk/" + k.route);
					label.textContent = __(k.title);
					li.style.display = "";
					first.parentElement.insertBefore(li, first.parentElement.querySelector(".vibe-fast-link") || first.parentElement.firstChild);
				}
			});
		};
		// the page changes all the time while typing: run the sidebar tidy-up at most once in a while, not on every change
		let hideTimer = null;
		new MutationObserver(() => { if (hideTimer) return; hideTimer = setTimeout(() => { hideTimer = null; hide(); }, 400); })
			.observe(document.body, { childList: true, subtree: true });

		kinds.forEach((k) => {
			frappe.ui.form.on(k.doctype, {
				refresh(frm) {
					if (!frm.is_new()) frm.add_custom_button(__(k.fresh), () => frappe.set_route(k.route));
					if (!frm.is_new() && frm.doc.docstatus === 0) {
						frm.add_custom_button(__("Edit in Fast Entry"), () => {
							const go = () => { window.vibe_fast_edit = { doctype: k.doctype, name: frm.doc.name }; frappe.set_route(k.route); };
							frm.is_dirty() ? frm.save().then(go) : go();
						});
						frm.change_custom_button_type(__("Edit in Fast Entry"), null, "primary");
					}
					const items = frm.doc.items || [];
					const blank = frm.is_new() && !frm.doc[k.party] && !frm.doc.is_return && !frm.doc.amended_from && !items.some((r) => r.item_code);
					if (blank && store) return frappe.set_route(k.route);
					// "Create > Sales/Purchase Invoice" from an order: the lines go to the Fast page, with the order link
					if (store && k.order && frm.is_new() && frm.doc[k.party] && !frm.doc.is_return && !frm.doc.amended_from
						&& items.length && items.every((r) => r[k.order[0]] && r[k.order[1]])) {
						window.vibe_fast_prefill = {
							doctype: k.doctype,
							party: frm.doc[k.party],
							lines: items.map((r) => ({ code: r.item_code, item_name: r.item_name, billed: r.custom_billed_as || "", qty: r.qty, rate: r.rate, order: r[k.order[0]], order_detail: r[k.order[1]] })),
						};
						frappe.set_route(k.route);
					}
				},
			});
		});
	}
})();
