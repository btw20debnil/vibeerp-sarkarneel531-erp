// Item, Customer and Supplier lists for a login that sees every store (RG Spare, the owner): a Store box opens on the
// login's own store and shows that store's records and those shared with it. Pick another store, or "All stores".
// A RG Shop-1 / RG Panel login has no box: its lists are already limited to its own store and what is shared with it.
(() => {
	const settings = (name) => (frappe.listview_settings[name] = frappe.listview_settings[name] || {});
	const hook = (doctype) => {
		const s = settings(doctype);
		const prev = s.onload;
		s.onload = function (listview) {
			if (prev) prev.apply(this, arguments);
			if (listview.__vibe_store_box) return;
			listview.__vibe_store_box = true;
			frappe.call({
				method: "sarkarneel531_erp.vibe_parts.store_sharing.picker",
				type: "GET",
				callback(r) {
					const info = r.message || {};
					if (!info.stores || !info.stores.length) return;
					const ALL = __("All stores");
					const apply = async (store) => {
						const field = { Item: "custom_store_group", Customer: "custom_customer_store", Supplier: "custom_supplier_store" }[doctype];
						try { listview.filter_area.remove(field); } catch (e) { /* no filter yet */ }
						if (!store || store === ALL) return listview.refresh();
						const f = (await frappe.call({ method: "sarkarneel531_erp.vibe_parts.store_sharing.scope_filter",
							type: "GET", args: { doctype, store } })).message;
						if (f && f.length) await listview.filter_area.add([[doctype, f[0], f[1], f[2]]]);
						else listview.refresh();
					};
					// a plain select in the filter row (not a list filter field, so it is never sent to the server as a column)
					const $box = $('<select class="form-control input-sm vibe-store-box" style="max-width:170px;margin-right:8px"></select>');
					[ALL, ...info.stores].forEach((o) => $box.append($("<option>").val(o).text(o === ALL ? o : __("Store") + ": " + o)));
					$box.val(info.own || ALL).on("change", () => apply($box.val()));
					listview.$page.find(".page-form .standard-filter-section").first().before($box);
					apply(info.own || ALL);
				},
			});
		};
	};
	["Item", "Customer", "Supplier"].forEach(hook);
})();
