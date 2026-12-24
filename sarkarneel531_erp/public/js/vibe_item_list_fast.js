// The Item box's list opens without freezing the screen. An empty box lists every item (over a thousand), and drawing them
// all took a quarter of a second or more, several times over, each time the cursor came to the box. Now only the first lines
// are drawn, and the rest as the list is scrolled or walked with the arrow keys. Nothing is left out of the list.
(() => {
	const proto = frappe.ui.form.ControlLink && frappe.ui.form.ControlLink.prototype;
	if (!proto || proto.__vibe_item_list_fast) return;
	proto.__vibe_item_list_fast = true;
	const FIRST = 40, MORE = 80;

	// the drawn lines are always the first of aw.suggestions, in order, so a line's place still tells its suggestion
	const speedUp = (aw) => {
		const { evaluate, goto, previous, item } = aw;
		const left = () => (aw.suggestions || []).length - aw.ul.children.length;
		const draw = (count) => {
			const at = aw.ul.children.length;
			const lines = document.createDocumentFragment();
			aw.suggestions.slice(at, at + count).forEach((s, i) => lines.appendChild(item.call(aw, s, aw.input.value, at + i)));
			aw.ul.appendChild(lines);
		};
		aw.evaluate = function () {
			// an empty fragment adds nothing to the list
			this.item = (s, value, i) => (i < FIRST ? item.call(this, s, value, i) : document.createDocumentFragment());
			try {
				return evaluate.apply(this, arguments);
			} finally {
				this.item = item;
			}
		};
		aw.goto = function (i) {
			if (i >= this.ul.children.length - 5 && left() > 0) draw(Math.max(MORE, i + 6 - this.ul.children.length));
			return goto.apply(this, arguments);
		};
		// up from the first line goes to the very last one
		aw.previous = function () {
			if (this.index <= 0 && left() > 0) draw(left());
			return previous.apply(this, arguments);
		};
		aw.ul.addEventListener("scroll", () => {
			if (aw.ul.scrollTop + aw.ul.clientHeight * 3 > aw.ul.scrollHeight && left() > 0) draw(MORE);
		}, { passive: true });
	};

	const setup = proto.setup_awesomeplete;
	proto.setup_awesomeplete = function () {
		const out = setup.apply(this, arguments);
		if (this.df && this.df.options === "Item" && this.awesomplete && this.awesomplete.ul) speedUp(this.awesomplete);
		return out;
	};

	// the same as Frappe's (one line per value, its descriptions joined), without going through the whole list for each line
	const merge = proto.merge_duplicates;
	proto.merge_duplicates = function (results) {
		if (!Array.isArray(results) || results.length < 100) return merge.apply(this, arguments);
		const seen = new Map();
		results.forEach((r) => {
			const first = seen.get(r.value);
			if (!first) seen.set(r.value, r);
			else if (r.description) first.description += `, ${r.description}`;
		});
		return [...seen.values()];
	};
})();
