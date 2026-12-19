// The Item box (any document) searches 80 ms after the last key, not Frappe's built-in 500 ms, and Tab picks the highlighted item
// when what was typed matches it once spaces and special characters are ignored ("hon7c" for "HON 7C - MD"), like Enter does.
// Frappe sets that wait in ControlLink (link.js: debounce(on_input, 500)) for every link box. This replaces it for the
// Item box, without changing Frappe itself, so it travels with the app.
(function () {
	const WAIT_MS = 80;
	const proto = frappe.ui.form.ControlLink && frappe.ui.form.ControlLink.prototype;
	if (!proto || proto.__vibe_fast_item_search) return;
	proto.__vibe_fast_item_search = true;
	const original = proto.setup_awesomeplete;
	proto.setup_awesomeplete = function () {
		const out = original.apply(this, arguments);
		if (this.df && this.df.options === "Item" && this._debounced_input_handler && this.$input) {
			this.$input.off("input", this._debounced_input_handler);
			this._debounced_input_handler = frappe.utils.debounce(this.on_input.bind(this), WAIT_MS);
			this.$input.on("input", this._debounced_input_handler);
		}
		return out;
	};
	const norm = (s) => (s || "").toString().toLowerCase().replace(/[^\p{L}\p{N}]+/gu, "");
	const matches = proto.input_matches_item;
	proto.input_matches_item = function (input, item) {
		if (matches.apply(this, arguments)) return true;
		if (!(this.df && this.df.options === "Item") || !input || !item) return false;
		const q = norm(input);
		return !!q && [item.label, item.value, item.description].some((v) => norm(v).includes(q));
	};
})();
