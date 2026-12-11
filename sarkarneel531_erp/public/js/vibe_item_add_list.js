// RG Spare: "Add Item" on the item list opens a small pop-up with only Item Name, the alias table, Item Group and
// Main group (filled by itself, the group above the Item Group). The new item gets the default unit (Stock Settings,
// Pcs), Maintain Stock and Allow Sales ticked. "Edit Full Form" opens the whole item form instead.
// ERPNext's own pop-up can't hold a table, so the list's Add button uses this one (a list setting, nothing replaced).
(() => {
	const settings = (frappe.listview_settings["Item"] = frappe.listview_settings["Item"] || {});

	const parent_of = async (group) =>
		(await frappe.db.get_value("Item Group", group, "parent_item_group"))?.message?.parent_item_group || null;

	const main_group_of = async (group) => {
		let g = group;
		for (let i = 0; g && i < 20; i++) {
			const parent = await parent_of(g);
			if (!parent || !(await parent_of(parent))) return g;
			g = parent;
		}
		return g;
	};

	const open = () => {
		const d = new frappe.ui.Dialog({
			title: __("New Item"),
			fields: [
				{ fieldname: "item_code", label: __("Item Name"), fieldtype: "Data", reqd: 1 },
				{
					fieldname: "aliases",
					label: __("Other names (alias)"),
					fieldtype: "Table",
					cannot_add_rows: 0,
					in_place_edit: 1,
					data: [],
					fields: [{ fieldname: "alias_name", label: __("Alias"), fieldtype: "Data", in_list_view: 1 }],
				},
				{ fieldtype: "Section Break" },
				{
					fieldname: "item_group",
					label: __("Item Group"),
					fieldtype: "Link",
					options: "Item Group",
					reqd: 1,
					async onchange() {
						const g = d.get_value("item_group");
						d.set_value("main_group", g ? await main_group_of(g) : "");
					},
				},
				{ fieldtype: "Column Break" },
				{ fieldname: "main_group", label: __("Main group"), fieldtype: "Data", read_only: 1, description: __("Filled by itself") },
			],
			primary_action_label: __("Save"),
			async primary_action(v) {
				const aliases = (v.aliases || [])
					.map((r) => (r.alias_name || "").trim())
					.filter(Boolean)
					.map((alias_name) => ({ alias_name }));
				const stock_uom = (await frappe.db.get_single_value("Stock Settings", "stock_uom")) || "Pcs";
				d.disable_primary_action();
				try {
					const doc = await frappe.db.insert({
						doctype: "Item",
						item_code: v.item_code.trim(),
						item_group: v.item_group,
						stock_uom,
						is_stock_item: 1,
						is_sales_item: 1,
						custom_alias_rows: aliases,
					});
					d.hide();
					frappe.show_alert({ message: __("Item {0} added", [doc.name]), indicator: "green" });
					window.cur_list?.refresh?.();
				} finally {
					d.enable_primary_action();
				}
			},
			secondary_action_label: __("Edit Full Form"),
			secondary_action() {
				d.hide();
				frappe.new_doc("Item");
			},
		});
		d.show();
	};

	settings.primary_action = () => {
		if (!frappe.model.can_create("Item")) return frappe.new_doc("Item");
		open();
	};
})();
