// Quantities are whole numbers in this shop: show 10, not 10.000, in reports and lists too (reports ask Frappe to
// always show decimals). Only columns whose name has "qty" in it, and only whole values; rates and amounts untouched.
(() => {
	const F = frappe.form.formatters;
	if (!F || F.__vibe_whole_qty) return;
	const orig = F.Float;
	F.Float = function (value, docfield, options, doc) {
		const fn = (docfield && (docfield.fieldname || docfield.id)) || "";
		if (/qty/i.test(fn) && value !== null && value !== "" && !isNaN(value) && flt(value) % 1 === 0
			&& !(docfield.options && String(docfield.options).trim())) {
			return frappe.form.formatters._right(format_number(value, null, 0), options);
		}
		return orig.apply(this, arguments);
	};
	F.__vibe_whole_qty = true;
})();
