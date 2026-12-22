// The item box takes only what can still lead to an item, like Tally: a letter that would leave no item name, code or
// other name matching what is typed is not entered (the box gives a short red flash instead). Spaces and symbols are
// always allowed, as the search ignores them ("hot40" finds "INF HOT 40 i"). The names come once per page from
// vibe_parts/item_search.type_index (only the login's own store's items) and are refreshed every few minutes.
(() => {
	if (window.vibe_item_type_guard) return;
	window.vibe_item_type_guard = true;
	const REFRESH_MS = 5 * 60 * 1000;
	let index = null, loadedAt = 0, loading = null;
	const norm = (s) => String(s || "").toLowerCase().replace(/[^0-9a-z\u0080-\uffff]+/g, "");
	const load = () => {
		if (loading || (index !== null && Date.now() - loadedAt < REFRESH_MS)) return;
		loading = frappe.xcall("sarkarneel531_erp.vibe_parts.item_search.type_index")
			.then((r) => { index = (r && r.index) || null; loadedAt = Date.now(); })
			.catch(() => {})
			.finally(() => { loading = null; });
	};
	const itemBox = (el) => {
		if (!el || el.tagName !== "INPUT") return false;
		const ctl = el.closest('.frappe-control[data-fieldtype="Link"]');
		return !!ctl && el.getAttribute("data-fieldname") === "item_code";
	};
	const css = document.createElement("style");
	css.textContent = "input.vibe-no-match { box-shadow: 0 0 0 2px #e8a29b !important; transition: box-shadow .15s; }";
	document.head.appendChild(css);
	const refuse = (el) => {
		el.classList.add("vibe-no-match");
		clearTimeout(el.vibe_flash);
		el.vibe_flash = setTimeout(() => el.classList.remove("vibe-no-match"), 350);
	};

	document.addEventListener("focusin", (e) => { if (itemBox(e.target)) load(); }, true);
	document.addEventListener("beforeinput", (e) => {
		const el = e.target;
		if (!itemBox(el) || !index || !e.inputType || !e.inputType.startsWith("insert") || e.isComposing) return;
		const added = e.data != null ? e.data : (e.dataTransfer && e.dataTransfer.getData("text")) || "";
		if (!norm(added)) return; // spaces and symbols: always fine
		const start = el.selectionStart ?? el.value.length, end = el.selectionEnd ?? el.value.length;
		const next = norm(el.value.slice(0, start) + added + el.value.slice(end));
		if (next && !index.includes(next)) {
			e.preventDefault();
			refuse(el);
		}
	}, true);
	// a new item made in this page is typeable at once
	$(document).on("save", (ev, doc) => { if (doc && doc.doctype === "Item") loadedAt = 0; });
})();
