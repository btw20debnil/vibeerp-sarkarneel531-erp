// The item box's drop-down on bills and orders (RG Spare):
// - the highlighted line is a soft blue bar instead of Frappe's grey,
// - in each name the typed letters are blue and the rest stays black (spaces and symbols are ignored, so "hot 1" marks
//   "HOT 1" in "INF HOT 10"; words typed in another order are each marked),
// - each line shows the item's stock on the right (the login's own store; vibe_parts/stock_query.stock_many), and the list
//   is wider to make room.
(() => {
	if (window.vibe_item_list_look) return;
	window.vibe_item_list_look = true;
	const proto = frappe.ui.form.ControlLink && frappe.ui.form.ControlLink.prototype;
	if (!proto) return;

	const css = document.createElement("style");
	css.textContent = `
		.awesomplete > [role="listbox"].vibe-item-list { min-width: 460px; }
		.vibe-item-list > [role="option"] { display: flex; align-items: center; gap: 12px; border-left: 3px solid transparent; }
		.vibe-item-list > [role="option"] > p { flex: 1 1 auto; min-width: 0; }
		.awesomplete > [role="listbox"].vibe-item-list > [role="option"]:hover,
		.awesomplete > [role="listbox"].vibe-item-list > [role="option"][aria-selected="true"] { background-color: #eaf1f8; border-left-color: #3a6ea5; }
		.vibe-item-list mark.vibe-hit { background: none; color: #2e64a3; padding: 0; font-weight: 700; }
		.vibe-item-list .vibe-stock { flex: 0 0 auto; margin-left: auto; min-width: 56px; text-align: right; font-variant-numeric: tabular-nums;
			font-size: 12px; color: #4a5565; }
		.vibe-item-list .vibe-stock.none { color: #9aa3ae; }
		.vibe-item-list .vibe-stock.short { color: #b4433a; }
		.vibe-item-list .vibe-stock-head { flex: 0 0 auto; margin-left: auto; font-size: 11px; color: #9aa3ae; }
	`;
	document.head.appendChild(css);

	const esc = (s) => frappe.utils.escape_html(String(s == null ? "" : s));
	const isChar = (ch) => /[\p{L}\p{N}]/u.test(ch);
	const norm = (s) => [...String(s || "")].filter(isChar).join("").toLowerCase();
	// the spans of `text` that the typed words cover, ignoring spaces and symbols
	const spans = (text, typed) => {
		const map = [];
		let flat = "";
		[...text].forEach((ch, i) => { if (isChar(ch)) { flat += ch.toLowerCase(); map.push(i); } });
		const find = (q) => {
			const at = q ? flat.indexOf(q) : -1;
			return at < 0 ? null : [map[at], map[at + q.length - 1] + 1];
		};
		const whole = find(norm(typed));
		if (whole) return [whole];
		const out = String(typed || "").split(/\s+/).map((w) => find(norm(w))).filter(Boolean).sort((a, b) => a[0] - b[0]);
		return out.reduce((acc, s) => {
			const last = acc[acc.length - 1];
			if (last && s[0] <= last[1]) last[1] = Math.max(last[1], s[1]); else acc.push([...s]);
			return acc;
		}, []);
	};
	const marked = (text, typed) => {
		let html = "", at = 0;
		for (const [s, e] of spans(text, typed)) {
			html += esc(text.slice(at, s)) + `<mark class="vibe-hit">${esc(text.slice(s, e))}</mark>`;
			at = e;
		}
		return html + esc(text.slice(at));
	};

	const stock = {}; // item: [qty, when]
	const asked = new Set();
	const fetchStock = (codes, again) => {
		const want = codes.filter((c) => !asked.has(c) && !(stock[c] && Date.now() - stock[c][1] < 60000));
		if (!want.length) return;
		want.forEach((c) => asked.add(c));
		frappe.xcall("sarkarneel531_erp.vibe_parts.stock_query.stock_many", { codes: want }).then((r) => {
			const now = Date.now();
			Object.entries(r || {}).forEach(([c, q]) => { stock[c] = [q, now]; });
			want.forEach((c) => asked.delete(c));
			again();
		}).catch(() => want.forEach((c) => asked.delete(c)));
	};
	const qtyText = (q) => (Math.abs(q) % 1 ? q.toFixed(2) : String(Math.round(q)));

	const decorate = (ctl) => {
		const aw = ctl.awesomplete;
		if (!aw || !aw.ul) return;
		const typed = ctl.$input ? ctl.$input.val() : "";
		const missing = [];
		Array.from(aw.ul.children).forEach((li, i) => {
			const s = aw.suggestions && aw.suggestions[i];
			const value = String((s && s.value) || "");
			if (!value || (value.includes("__link_option") && !value.includes("::"))) return; // Create new, Advanced Search, notes
			const code = value.split("::")[0];
			const strong = li.querySelector("p > strong") || li.querySelector("p");
			if (strong) {
				const label = (s && s.label) || strong.textContent;
				const key = `${typed}|${label}`;
				if (strong.dataset.vibeKey !== key) {
					strong.dataset.vibeKey = key;
					strong.innerHTML = marked(String(label), typed);
				}
			}
			let tag = li.querySelector(".vibe-stock");
			const have = stock[code];
			if (!have) missing.push(code);
			const text = have ? qtyText(have[0]) : "…";
			const cls = "vibe-stock" + (have && have[0] <= 0 ? (have[0] < 0 ? " short" : " none") : "");
			if (!tag) {
				tag = document.createElement("span");
				li.appendChild(tag);
			}
			if (tag.textContent !== text) tag.textContent = text;
			if (tag.className !== cls) tag.className = cls;
			tag.title = __("Stock");
		});
		if (missing.length) fetchStock([...new Set(missing)], () => decorate(ctl));
	};

	const original = proto.setup_awesomeplete;
	proto.setup_awesomeplete = function () {
		const out = original.apply(this, arguments);
		const ctl = this;
		if (!(this.df && this.df.options === "Item" && this.awesomplete && this.awesomplete.ul)) return out;
		this.awesomplete.ul.classList.add("vibe-item-list");
		let queued = false;
		new MutationObserver(() => {
			if (queued) return;
			queued = true;
			requestAnimationFrame(() => { queued = false; decorate(ctl); });
		}).observe(this.awesomplete.ul, { childList: true });
		return out;
	};
})();
