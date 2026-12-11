// Add Item pop-up (RG Spare). Which boxes it shows comes from the field settings in setup/install.py
// (Item Name, the alias table, Item Group, Main group). This script only reacts when that pop-up opens:
// it hides the unit box (the item gets the default unit, Pcs), locks Main group and fills it with the group
// above the Item Group as soon as one is picked. Nothing of ERPNext's pop-up is replaced.
(() => {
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

	const lock = (field) => field && field.$input && field.$input.prop("readonly", true).css("cursor", "default");

	const setup = (d) => {
		if (!d || d.__vibe_item || d.doc?.doctype !== "Item" || !d.fields_dict?.item_group) return;
		d.__vibe_item = true;
		if (d.fields_dict.stock_uom) d.set_df_property("stock_uom", "hidden", 1);
		const main = d.fields_dict.main_group;
		lock(main);
		if (!main) return;
		const fill = async () => {
			const value = d.get_value("item_group");
			await d.set_value("main_group", value ? await main_group_of(value) : null);
			lock(main);
		};
		d.fields_dict.item_group.$input?.on("awesomplete-selectcomplete change blur", () => setTimeout(fill, 50));
		if (d.get_value("item_group")) fill();
	};

	$(document).on("shown.bs.modal", () => setup(window.cur_dialog));
})();
