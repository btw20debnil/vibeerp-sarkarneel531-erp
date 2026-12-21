// Hides the Taxes links that ERPNext adds by script (sidebar and workspace shortcuts): RG Spare charges no tax. Screen only.
(() => {
	if (window.vibe_no_tax) return;
	window.vibe_no_tax = true;
	const sweep = () => {
		document.querySelectorAll(".sidebar-item-container, .desk-sidebar .sidebar-item-label, .shortcut-widget-box, .standard-sidebar-item, .sidebar-item-label").forEach((el) => {
			const txt = (el.getAttribute("item-name") || el.getAttribute("data-widget-label") || el.textContent || "").trim();
			if (/^taxes$/i.test(txt)) (el.closest(".sidebar-item-container, .shortcut-widget-box, .standard-sidebar-item") || el).style.display = "none";
		});
	};
	let t = null;
	new MutationObserver(() => { clearTimeout(t); t = setTimeout(sweep, 150); }).observe(document.body, { childList: true, subtree: true });
	sweep();
})();
