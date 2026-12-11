// RG Spare: "Add Item" on the item list opens a small pop-up with only Item Name, the alias table, Item Group and
// Main group (filled by itself, the group above the Item Group). The new item gets the default unit (Stock Settings,
// Pcs), Maintain Stock and Allow Sales ticked. "Edit Full Form" opens the whole item form instead.
// The same alias can't be given twice: a repeat stays where it was typed so the user can change it, but its row is
// marked red with a message, and Save refuses until it is changed or removed (compared without spaces and capitals,
// so "ABC 1" and "abc1" count as the same).
// ERPNext's own pop-up can't hold a table, so the list's Add button uses this one (a list setting, nothing replaced).
(() => {
	const settings = (frappe.listview_settings["Item"] = frappe.listview_settings["Item"] || {});
	const esc = (s) => frappe.utils.escape_html(String(s ?? ""));
	const key = (s) => String(s || "").replace(/\s+/g, "").toLowerCase();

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

	// every row that repeats an earlier row, with the earlier alias
	const repeats = (rows) => {
		const seen = new Map();
		const out = [];
		for (const r of rows || []) {
			const k = key(r.alias_name);
			if (!k) continue;
			if (seen.has(k)) out.push({ row: r, earlier: seen.get(k) });
			else seen.set(k, (r.alias_name || "").trim());
		}
		return out;
	};

	const open = () => {
		let d;
		const table = () => d.fields_dict.aliases;
		const rows = () => table().df.data || [];

		const say = (list) =>
			frappe.msgprint({
				title: __("Alias already added"),
				indicator: "red",
				message:
					list
						.map(({ row, earlier }) =>
							(row.alias_name || "").trim() === earlier
								? __("{0} is already an alias of this item.", [`<b>${esc(earlier)}</b>`])
								: __("{0} is the same as the alias {1} already added.", [`<b>${esc(row.alias_name)}</b>`, `<b>${esc(earlier)}</b>`])
						)
						.join("<br>") + "<br><br>" + __("Change or remove the row marked in red. Each alias can be given only once."),
			});

		// mark the repeated rows red (the rows stay as typed)
		const mark = () => {
			const bad = new Set(repeats(rows()).map((x) => x.row));
			for (const gr of table().grid.grid_rows || []) {
				const on = bad.has(gr.doc);
				$(gr.wrapper)
					.toggleClass("vibe-alias-repeat", on)
					.css({ "background-color": on ? "var(--red-50, #fff5f5)" : "", "box-shadow": on ? "inset 3px 0 0 var(--red-500, #e03636)" : "" });
				$(gr.wrapper).find("input").css("color", on ? "var(--red-600, #c92a2a)" : "");
			}
		};

		// typed into an alias box: a repeat is kept, marked and explained
		function on_alias() {
			setTimeout(() => {
				mark();
				const list = repeats(rows());
				if (list.length) say(list);
			}, 0);
		}

		d = new frappe.ui.Dialog({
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
					fields: [{ fieldname: "alias_name", label: __("Alias"), fieldtype: "Data", in_list_view: 1, onchange: on_alias }],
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
				const list = repeats(rows());
				if (list.length) {
					mark();
					say(list);
					return;
				}
				const aliases = rows()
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
		// rows removed or redrawn: mark again
		table().grid.wrapper.on("click", ".grid-remove-rows, .grid-delete-row", () => setTimeout(mark, 50));
		d.show();
	};

	settings.primary_action = () => {
		if (!frappe.model.can_create("Item")) return frappe.new_doc("Item");
		open();
	};
})();
