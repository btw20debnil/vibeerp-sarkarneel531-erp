// Sales Invoice: the Item box searches 80 ms after the last key, not Frappe's built-in 500 ms.
// Frappe sets that wait in ControlLink (link.js: debounce(on_input, 500)) for every link box. This replaces it for the
// Item box on a Sales Invoice only, without changing Frappe itself, so it travels with the app.
(function () {
	const WAIT_MS = 80;
	const proto = frappe.ui.form.ControlLink && frappe.ui.form.ControlLink.prototype;
	if (!proto || proto.__vibe_fast_item_search) return;
	proto.__vibe_fast_item_search = true;
	const original = proto.setup_awesomeplete;
	proto.setup_awesomeplete = function () {
		const out = original.apply(this, arguments);
		const form = this.frm || (this.grid && this.grid.frm) || (this.doc && this.doc.parenttype ? { doctype: this.doc.parenttype } : null);
		const in_sales_invoice = (form && form.doctype === "Sales Invoice") || (this.df && this.df.parent === "Sales Invoice Item");
		if (this.df && this.df.options === "Item" && in_sales_invoice && this._debounced_input_handler && this.$input) {
			this.$input.off("input", this._debounced_input_handler);
			this._debounced_input_handler = frappe.utils.debounce(this.on_input.bind(this), WAIT_MS);
			this.$input.on("input", this._debounced_input_handler);
		}
		return out;
	};
})();
