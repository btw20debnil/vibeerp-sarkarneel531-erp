// Item list shows the item name once: hides the ID box and the ID column (same text as Item Name). Viberp.
(() => {
	const onItemList = () => (document.body.getAttribute("data-route") || "").toLowerCase().startsWith("list/item/");
	const run = () => {
		if (!onItemList()) return;
		document.querySelectorAll('.standard-filter-section [data-fieldname="name"]').forEach((e) => {
			(e.closest(".frappe-control") || e.closest(".form-group") || e).style.display = "none";
		});
		const head = document.querySelector(".list-row-head");
		if (!head) return;
		const cols = [...head.querySelectorAll(".list-row-col")];
		const idx = cols.findIndex((c) => c.textContent.trim() === "ID");
		if (idx < 0) return;
		document.querySelectorAll(".list-row-head, .list-row-container .list-row").forEach((row) => {
			const c = row.querySelectorAll(".list-row-col")[idx];
			if (c) c.style.display = "none";
		});
	};
	new MutationObserver(run).observe(document.body, { childList: true, subtree: true });
	setInterval(run, 700);
})();
