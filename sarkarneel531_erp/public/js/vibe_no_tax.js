// Hides India Compliance / tax UI that is injected by script (buttons, menu items, workspace links). Screen only.
(() => {
	if (window.vibe_no_tax) return;
	window.vibe_no_tax = true;
	const BUTTONS = /e-?way\s?bill|e-?invoice/i;

	const sweep = () => {
		document.querySelectorAll(".sidebar-item-container, .desk-sidebar .sidebar-item-label, .shortcut-widget-box, .standard-sidebar-item, .sidebar-item-label").forEach((el) => {
			const txt = (el.getAttribute("item-name") || el.getAttribute("data-widget-label") || el.textContent || "").trim();
			if (/^taxes$/i.test(txt)) (el.closest(".sidebar-item-container, .shortcut-widget-box, .standard-sidebar-item") || el).style.display = "none";
		});
		document.querySelectorAll(".page-actions .inner-group-button .dropdown-menu a, .page-actions .menu-btn-group .dropdown-menu a, .page-actions .btn").forEach((el) => {
			const txt = (el.textContent || "").trim();
			if (BUTTONS.test(txt) && !/stock query/i.test(txt)) (el.closest("li") && !el.matches(".btn") ? el.closest("li") : el).style.display = "none";
		});
		document.querySelectorAll(".page-actions .inner-group-button > button").forEach((el) => {
			if (BUTTONS.test(el.textContent || "")) (el.closest(".inner-group-button") || el).style.display = "none";
		});
		document.querySelectorAll(".form-layout .form-grid .grid-heading-row [data-fieldname='gst_hsn_code'], .form-layout [data-fieldname='gst_hsn_code']").forEach((el) => { el.style.display = "none"; });
	};
	let t = null;
	new MutationObserver(() => { clearTimeout(t); t = setTimeout(sweep, 150); }).observe(document.body, { childList: true, subtree: true });
	sweep();
})();
