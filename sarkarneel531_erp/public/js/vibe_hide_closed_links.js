// The Quality workspace is out of the menus for everyone. Module pages (Stock, Selling...) list every report and screen of the module, also those this login may not open
// (Delivery Note, Timesheet, Assets, Manufacturing, Projects are closed to the stores: store_menus.py). Those links are
// hidden, so a store login only sees what it can use. ERPNext's getting-started checklist is hidden for store logins too.
(() => {
	if (window.vibe_hide_closed_links) return;
	window.vibe_hide_closed_links = true;
	const boss = () => frappe.session.user === "Administrator" || frappe.user.has_role("System Manager");
	let readable = null;
	let reports = null;
	const slug = (dt) => (frappe.router && frappe.router.slug ? frappe.router.slug(dt) : dt.toLowerCase().replace(/ /g, "-"));
	const allowed = (href) => {
		const path = decodeURIComponent((href || "").split("?")[0].split("#")[0]).replace(/^https?:\/\/[^/]+/, "");
		const rep = path.match(/\/query-report\/([^/]+)/) || path.match(/\/report\/([^/]+)/);
		if (rep) return !reports || reports.has(rep[1]);
		const m = path.match(/^\/(?:desk|app)\/([^/]+)(?:\/(?:view\/[^/]+|new)?)?\/?$/);
		if (!m || !readable) return true;
		return readable.has(m[1]) || !frappe.boot.user.all_doctype_slugs?.has?.(m[1]);
	};
	// out of the menus for everyone, the Administrator too (the module is closed to store logins in store_menus.py)
	const HIDDEN_FOR_ALL = ["Quality"];
	const hideForAll = () => {
		document.querySelectorAll("a[title], button[title], a[aria-label], button[aria-label], .sidebar-item-container[item-name]").forEach((el) => {
			const name = el.getAttribute("title") || el.getAttribute("aria-label") || el.getAttribute("item-name");
			if (HIDDEN_FOR_ALL.includes(name) && el.style.display !== "none") el.style.display = "none";
		});
	};
	const sweep = () => {
		hideForAll();
		if (!frappe.boot || !frappe.boot.user || boss()) return;
		if (!readable) {
			readable = new Set((frappe.boot.user.can_read || []).map(slug));
			const all = Object.keys(frappe.boot.user.all_reports || {});
			reports = all.length ? new Set(all) : null;
			// every doctype the site knows, so a link that is not a doctype (a page, a workspace) is left alone
			frappe.boot.user.all_doctype_slugs = new Set(
				[...(frappe.boot.user.can_read || []), ...(frappe.boot.user.can_search || [])].map(slug)
			);
		}
		document.querySelectorAll("a.link-item[href], .widget-body a[href], .shortcut-widget-box a[href]").forEach((a) => {
			if (!allowed(a.getAttribute("href"))) {
				const item = a.closest(".link-item, .shortcut-widget-box, li") || a;
				if (item.style.display !== "none") item.style.display = "none";
			}
		});
		document.querySelectorAll(".onboarding-widget-box, .widget.onboarding-widget-box, [class*=onboarding]").forEach((w) => {
			if (w.closest(".layout-main-section, .workspace-container") && w.style.display !== "none") w.style.display = "none";
		});
	};
	let t = null;
	new MutationObserver(() => { if (t) return; t = setTimeout(() => { t = null; sweep(); }, 300); }).observe(document.body, { childList: true, subtree: true });
	$(document).on("page-change", () => setTimeout(sweep, 300));
})();
