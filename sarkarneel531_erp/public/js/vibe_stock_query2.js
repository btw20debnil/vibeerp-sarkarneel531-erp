// Stock Query (Viberp): a dialog with an item's quantity in each warehouse, searchable by name or alias. Dialog only.
// Opened by the Stock Query button on every voucher with items, the floating button on the counter, or Alt+S (like Tally).
// (New file name: the ready-made stock part had overwritten vibe_stock_query.js and lost Alt+S.)
(() => {
	const esc = (s) => frappe.utils.escape_html(s == null ? "" : String(s));
	const VOUCHERS = ["Quotation", "Sales Order", "Delivery Note", "Sales Invoice", "POS Invoice", "Purchase Order", "Purchase Receipt",
		"Purchase Invoice", "Stock Entry", "Material Request", "Payment Entry", "Journal Entry"];
	const onPos = () => /point-of-sale/.test((window.location.pathname || "") + (window.location.hash || ""));

	if (!window.vibe_stock_open) {
		window.vibe_stock_open = (defaultItem) => {
			if (window.vibe_stock_dialog && window.vibe_stock_dialog.display) return;
			const d = new frappe.ui.Dialog({
				title: __("Stock Query"),
				fields: [
					{ fieldname: "txt", label: __("Search name or alias"), fieldtype: "Data" },
					{ fieldname: "found", fieldtype: "HTML" },
					{ fieldname: "item", label: __("Item Name"), fieldtype: "Link", options: "Item", default: defaultItem, change: () => show() },
					{ fieldname: "stock", fieldtype: "HTML" },
				],
			});
			window.vibe_stock_dialog = d;
			// back to the field the user was typing in, so nothing typed on the voucher is lost
			const back = document.activeElement;
			d.onhide = () => { window.vibe_stock_dialog = null; if (back && back.isConnected) setTimeout(() => back.focus(), 50); };
			let timer = null;
			const find = async () => {
				const txt = d.get_value("txt") || "";
				const box = d.fields_dict.found.$wrapper;
				if (txt.replace(/[^0-9a-z]/gi, "").length < 2) return box.empty();
				const items = (await frappe.call("sarkarneel531_erp.vibe_parts.stock_query.find", { txt })).message || [];
				box.html(items.length ? items.map((i) => `<div class="vq-item" data-code="${esc(i.item_code)}" style="cursor:pointer;padding:3px 6px;border-bottom:1px solid #eee;">` +
					`<b>${esc(i.item_code)}</b> <span class="text-muted">${esc(i.aliases.map((a) => a.name).join(", "))}</span></div>`).join("")
					: `<p class="text-muted">${__("Nothing found")}</p>`);
				box.find(".vq-item").on("click", function () { d.set_value("item", this.getAttribute("data-code")); box.empty(); });
			};
			d.fields_dict.txt.$input.on("input", () => { clearTimeout(timer); timer = setTimeout(find, 250); });
			const show = async () => {
				const item = d.get_value("item");
				const box = d.fields_dict.stock.$wrapper;
				if (!item) return box.empty();
				const r = (await frappe.call("sarkarneel531_erp.vibe_parts.stock_query.stock", { item_code: item })).message;
				const body = r.rows.map((x) => `<tr><td>${esc(x.warehouse)}</td><td class="text-right">${format_number(x.actual_qty, null, 0)}</td>` +
					`<td class="text-right">${format_number(x.reserved_qty, null, 0)}</td></tr>`).join("");
				const total = r.rows.reduce((t, x) => t + flt(x.actual_qty), 0);
				box.html(body ? `<table class="table table-bordered"><tr><th>${__("Warehouse")}</th><th class="text-right">${__("In stock")} (${esc(r.uom || "")})</th>` +
					`<th class="text-right">${__("Reserved")}</th></tr>${body}<tr><th>${__("Total")}</th><th class="text-right">${format_number(total, null, 0)}</th><th></th></tr></table>`
					: `<p class="text-muted">${__("No stock of this item in any warehouse.")}</p>`);
			};
			d.show();
			show();
			setTimeout(() => d.fields_dict.txt.$input.focus(), 300);
		};

		// floating button on the Point of Sale counter
		setInterval(() => {
			let b = document.getElementById("vibe-pos-stock-btn");
			if (onPos() && !b) {
				b = document.createElement("button");
				b.id = "vibe-pos-stock-btn";
				b.className = "btn btn-primary btn-sm";
				b.style.cssText = "position:fixed;right:16px;bottom:16px;z-index:1050;box-shadow:0 2px 6px rgba(0,0,0,.3);";
				b.textContent = __("Stock Query (Alt+S)");
				b.addEventListener("click", () => window.vibe_stock_open());
				document.body.appendChild(b);
			} else if (!onPos() && b) b.remove();
		}, 800);
	}

	window.vibe_stock_row = window.vibe_stock_row || null;
	if (!window.vibe_stock_listening) {
		window.vibe_stock_listening = true;
		document.addEventListener("focusin", (e) => {
			const name = e.target.closest?.(".grid-row")?.getAttribute("data-name");
			if (name) window.vibe_stock_row = name;
		}, true);
	}

	// the item of the line the user is on (or the last line with an item)
	const currentItem = (frm) => {
		const rows = (frm && frm.doc && frm.doc.items) || [];
		const row = rows.find((r) => r.name === window.vibe_stock_row) || [...rows].reverse().find((r) => r.item_code);
		return row && row.item_code;
	};

	// Alt+S (like Tally): on a voucher form or the counter. e.code is used so it also works where Alt+S types a symbol.
	if (!window.vibe_stock_key) {
		window.vibe_stock_key = true;
		document.addEventListener("keydown", (e) => {
			if (!e.altKey || e.ctrlKey || e.metaKey || e.shiftKey || e.code !== "KeyS") return;
			const frm = window.cur_frm;
			const onVoucher = frm && VOUCHERS.includes(frm.doctype) && /\/(desk|app)\//.test(window.location.pathname) &&
				frappe.get_route && frappe.get_route()[0] === "Form";
			if (!onVoucher && !onPos()) return;
			e.preventDefault();
			e.stopPropagation();
			window.vibe_stock_open(onVoucher ? currentItem(frm) : undefined);
		}, true);
	}

	window.vibe_stock_forms2 = window.vibe_stock_forms2 || {};
	if (frappe.ui && frappe.ui.form && frappe.ui.form.on) {
		for (const dt of VOUCHERS) {
			if (window.vibe_stock_forms2[dt]) continue;
			window.vibe_stock_forms2[dt] = true;
			frappe.ui.form.on(dt, {
				refresh: (frm) => {
					frm.add_custom_button(__("Stock Query (Alt+S)"), () => window.vibe_stock_open(currentItem(frm)));
				},
			});
		}
	}
})();
