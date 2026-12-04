// Item name once (Viberp): code and name are the same here. Hides the repeats that the property settings can't reach:
// the code line over the alias panel's rows, the name column in grids, and the ID filter/column of the Item list.
(() => {
	if (!document.getElementById("vibe-name-once-css")) {
		const st = document.createElement("style");
		st.id = "vibe-name-once-css";
		st.textContent = '.grid-row [data-fieldname="item_name"] { display: none !important; }';
		document.head.appendChild(st);
	}
	// alias panel: the header repeats the first row ("actual name"); keep only the stock figure
	const fixPanel = () => {
		const p = document.getElementById("vibe-alias-panel");
		if (!p) return;
		p.querySelectorAll(":scope > div:not([data-once])").forEach((el) => {
			const spans = el.querySelectorAll(":scope > span");
			if (spans.length && el.style.fontWeight === "600") {
				el.setAttribute("data-once", "1");
				spans[0].style.display = "none";
				if (spans.length === 1) el.style.display = "none";
			}
		});
	};
	// Item list: the ID box and ID column repeat the item name (ID is the same text)
	const fixItemList = () => {
		const r = (window.frappe && frappe.router && frappe.router.current_route) || [];
		if (!(r.includes("Item") || r.includes("item")) || !document.querySelector(".list-row-head")) return;
		document.querySelectorAll('.standard-filter-section [data-fieldname="name"]').forEach((e) => {
			(e.closest(".form-group") || e).style.display = "none";
		});
		const head = document.querySelector(".list-row-head");
		const cols = [...head.querySelectorAll(".list-row-col")];
		const idx = cols.findIndex((c) => c.textContent.trim() === "ID");
		if (idx < 0) return;
		document.querySelectorAll(".list-row-container .list-row, .list-row-head").forEach((row) => {
			const c = row.querySelectorAll(".list-row-col")[idx];
			if (c && !c.dataset.vibeOnce) {
				c.dataset.vibeOnce = "1";
				c.style.display = "none";
			}
		});
	};
	new MutationObserver(() => { fixPanel(); fixItemList(); }).observe(document.body, { childList: true, subtree: true });
})();
