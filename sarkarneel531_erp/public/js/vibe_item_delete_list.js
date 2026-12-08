// RG Spare: "Delete items" on the Item list. Deletes every item matching the list's filters, with its prices,
// in the background. The person types the number of items to confirm. Viberp.
(() => {
	const settings = (frappe.listview_settings["Item"] = frappe.listview_settings["Item"] || {});
	const before = settings.onload;
	const fmt = (n) => format_number(n || 0, null, 0);
	const TITLE = __("Deleting items");

	const on_event = (r) => {
		if (r.stage === "progress") {
			frappe.show_progress(TITLE, r.progress, r.total, __("Deleted {0} of {1}", [fmt(r.progress), fmt(r.total)]));
		} else if (r.stage === "failed") {
			frappe.hide_progress();
			frappe.msgprint({ title: __("Delete items"), indicator: "red", message: __("The delete stopped with an error.") });
		} else if (r.stage === "done") {
			frappe.hide_progress();
			let html = `<p>${__("Items deleted")}: <b>${fmt(r.deleted)}</b> ${__("of")} ${fmt(r.total)}<br>${__("Item prices deleted")}: <b>${fmt(r.prices_deleted)}</b></p>`;
			if (r.kept_count) {
				html += `<p><b>${__("Kept (still used elsewhere)")}: ${fmt(r.kept_count)}</b></p><ul>${(r.kept || [])
					.map((x) => `<li>${frappe.utils.escape_html(x)}</li>`)
					.join("")}</ul>`;
			}
			frappe.msgprint({ title: __("Items deleted"), indicator: r.kept_count ? "orange" : "green", message: html });
			window.cur_list?.refresh?.();
		}
	};

	if (!window.vibe_item_delete_bound) {
		window.vibe_item_delete_bound = true;
		frappe.realtime.on("vibe_item_delete", on_event);
	}

	settings.onload = function (listview) {
		if (typeof before === "function") before.call(this, listview);
		if (!frappe.model.can_delete("Item")) return;
		listview.page.add_inner_button(__("Delete items"), () => {
			const filters = listview.get_filters_for_args();
			if (!filters.length) {
				frappe.msgprint(__("Filter the item list first (for example Created On), so only the items you mean are deleted."));
				return;
			}
			frappe.call({
				method: "sarkarneel531_erp.vibe_parts.item_delete.count",
				type: "GET",
				args: { filters: JSON.stringify(filters) },
				callback(r) {
					const n = r.message || 0;
					const d = new frappe.ui.Dialog({
						title: __("Delete items"),
						fields: [
							{
								fieldtype: "HTML",
								options: `<p>${__("This deletes {0} items shown by the current filters, with their prices. It cannot be undone.", [fmt(n)])}</p>`,
							},
							{ fieldname: "confirm_count", fieldtype: "Int", label: __("Type {0} to confirm", [n]), reqd: 1 },
						],
						primary_action_label: __("Delete"),
						primary_action(v) {
							frappe.call({
								method: "sarkarneel531_erp.vibe_parts.item_delete.start",
								args: { filters: JSON.stringify(filters), confirm_count: v.confirm_count },
								callback(res) {
									if (!res.message) return;
									d.hide();
									frappe.show_progress(TITLE, 0, res.message.items, __("Starting..."));
								},
							});
						},
					});
					d.show();
				},
			});
		});
	};
})();
