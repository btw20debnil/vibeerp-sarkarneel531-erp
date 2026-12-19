// Fast Sale: the page where a sale is made, the way Tally does it. It makes an ordinary Sales Invoice (saved and submitted),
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

	frappe.standard_pages["fast-sale"] = function () {
		const wrapper = frappe.container.add_page("fast-sale");
		const page = frappe.ui.make_app_page({ parent: wrapper, title: __("Fast Sale"), single_column: true });
		const $root = $(`<div class="fs-wrap"></div>`).appendTo(page.main);
		build($root);
	};

	function build($root) {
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
				.fs-done h3{margin:0 0 6px}
				.fs-done .btn{margin:12px 6px 0}
			</style>
			<div class="fs-main">
				<div class="fs-top"><div class="fs-customer"></div></div>
				<div class="fs-hint">${__("Choose the customer, then type the item name, Enter. Qty, Enter. Rate, Enter. Enter on an empty Item box goes to Add invoice (Ctrl+Enter adds it from anywhere).")}</div>
				<table class="fs-table"><thead><tr><th style="width:34px">#</th><th>${__("Item")}</th><th style="width:22%">${__("Billed as")}</th><th style="width:90px">${__("Qty")}</th><th style="width:110px">${__("Rate")}</th><th style="width:130px" class="fs-amt">${__("Amount")}</th></tr></thead><tbody></tbody></table>
				<div class="fs-bottom"><div class="fs-total"></div><div><button class="btn btn-default btn-sm fs-clear">${__("Clear")}</button> <button class="btn btn-primary fs-add">${__("Add invoice")}</button></div></div>
				<div class="fs-msg"></div>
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
				options: "Customer",
				fieldname: "customer",
				label: __("Customer"),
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
				args: { customer: c },
				freeze: true,
				freeze_message: __("Loading items..."),
				callback(r) {
					items = (r.message || []).map((it) => ({ ...it, nc: norm(it.c), nn: norm(it.n), na: (it.a || []).map((a) => [a, norm(a)]) }));
					// a customer chosen after lines were typed: their rates change, the lines stay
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
				if (e.ctrlKey && e.key === "Enter") { e.preventDefault(); return submit(); }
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

		async function submit() {
			if (busy) return;
			const c = customer.get_value();
			if (!c) { note(__("Choose the customer first.")); return customer.$input && focus(customer.$input); }
			const lines = [];
			$tbody.children().each(function () {
				const pick = $(this).data("pick");
				if (pick) {
					lines.push({
						code: pick.c,
						billed: ($(this).find(".fs-billed").val() || "").trim(),
						qty: flt($(this).find(".fs-qty").val()) || 1,
						rate: flt($(this).find(".fs-rate").val()),
					});
				}
			});
			if (!lines.length) return note(__("Nothing to add yet."));
			busy = true;
			$add.prop("disabled", true).text(__("Adding..."));
			try {
				const r = await frappe.call({
					method: "sarkarneel531_erp.vibe_parts.fast_entry.create_sale",
					type: "POST",
					args: { customer: c, lines: JSON.stringify(lines) },
				});
				show_done(r.message);
			} catch (err) {
				note(__("The invoice was not made. See the message on the screen."));
			} finally {
				busy = false;
				$add.prop("disabled", false).text(__("Add invoice"));
			}
		}

		function show_done(res) {
			$main.prop("hidden", true);
			$done.prop("hidden", false).html(`
				<h3>${__("Invoice {0} saved and submitted", [esc(res.name)])}</h3>
				<div class="text-muted">${esc(customer.get_value())} · ${money(res.grand_total)}</div>
				<button class="btn btn-default fs-print">${__("Print")}</button>
				<button class="btn btn-primary fs-new">${__("New sale")}</button>`);
			$done.find(".fs-print").on("click", () => window.open(`/printview?doctype=Sales%20Invoice&name=${encodeURIComponent(res.name)}&trigger_print=1`));
			$done.find(".fs-new").on("click", reset).trigger("focus");
		}

		function reset() {
			$done.prop("hidden", true).empty();
			$main.prop("hidden", false);
			$tbody.empty();
			customer.set_value("");
			loaded_for = null;
			add_row();
			recalc();
			note("");
			setTimeout(() => customer.$input && focus(customer.$input), 100);
		}

		$add.on("click", submit);
		$root.find(".fs-clear").on("click", reset);
		$root.on("keydown", (e) => { if (e.ctrlKey && e.key === "Enter") { e.preventDefault(); submit(); } });
		recalc();
		setTimeout(() => customer.$input && focus(customer.$input), 300);
		$root.closest(".page-container").on("show", () => {
			if ($main.prop("hidden")) return;
			setTimeout(() => customer.$input && focus(customer.$input), 150);
		});
	}

	// ---- store logins: the Sales Invoice form is hidden; Fast Sale takes its place ----
	if (frappe.session.user !== "Administrator") {
		const hide = () => {
			document.querySelectorAll('.body-sidebar a[href*="sales-invoice"], .desk-sidebar a[href*="sales-invoice"], .layout-side-section a[href*="sales-invoice"], .shortcut-widget-box a[href*="sales-invoice"]').forEach((a) => {
				const box = a.closest(".sidebar-item-container, .sidebar-child-item, .shortcut-widget-box, li") || a;
				box.style.display = "none";
			});
			const side = document.querySelector(".body-sidebar .sidebar-items, .body-sidebar, .desk-sidebar");
			if (side && !side.querySelector(".vibe-fast-sale-link")) {
				const first = [...side.querySelectorAll(".sidebar-item-container")].find((n) => n.style.display !== "none");
				if (first && first.parentElement) {
					const li = first.cloneNode(true);
					li.classList.add("vibe-fast-sale-link");
					li.removeAttribute("item-name");
					li.querySelectorAll(".sidebar-child-item, .drop-icon, .sidebar-item-control").forEach((n) => n.remove());
					const a = li.querySelector("a");
					const label = li.querySelector(".sidebar-item-label");
					if (a && label) {
						a.setAttribute("href", "/desk/fast-sale");
						label.textContent = __("Fast Sale");
						li.style.display = "";
						first.parentElement.insertBefore(li, first.parentElement.firstChild);
					}
				}
			}
		};
		new MutationObserver(() => hide()).observe(document.body, { childList: true, subtree: true });
		frappe.ui.form.on("Sales Invoice", {
			refresh(frm) {
				const blank = frm.is_new() && !frm.doc.customer && !frm.doc.is_return && !frm.doc.amended_from && !(frm.doc.items || []).some((r) => r.item_code);
				if (blank) frappe.set_route("fast-sale");
			},
		});
	}
})();
