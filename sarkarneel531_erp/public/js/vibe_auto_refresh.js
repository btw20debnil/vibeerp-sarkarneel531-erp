// Keeps the browser on the latest version of this app's scripts: it asks the server for the app's version number when the
// tab comes back into view and every minute, and reloads the page itself when the number has changed. It waits while a
// form has unsaved changes, so nothing typed is lost.
(function () {
	if (window.vibe_auto_refresh) return;
	window.vibe_auto_refresh = true;
	let known = null, reloading = false;

	const dirty = () => {
		try { return !!(window.cur_frm && cur_frm.is_dirty && cur_frm.is_dirty()); } catch (e) { return false; }
	};
	const busy = () => dirty() || !!document.querySelector(".modal.show") || /fast-(sale|order|purchase)/.test(location.pathname) && [...document.querySelectorAll(".fs-item,.fs-qty,.fs-rate")].some((i) => i.value);

	async function check() {
		if (reloading || !window.frappe || !frappe.session || frappe.session.user === "Guest") return;
		let v;
		try {
			const r = await fetch("/api/method/sarkarneel531_erp.vibe_parts.fast_entry.app_version", { credentials: "same-origin", cache: "no-store" });
			if (!r.ok) return;
			v = (await r.json()).message;
		} catch (e) { return; }
		if (!v) return;
		if (known === null) { known = v; return; }
		if (v === known) return;
		if (busy()) { setTimeout(check, 10000); return; } // after the person is done with what is on screen
		reloading = true;
		if (frappe.show_alert) frappe.show_alert({ message: __("Updated. Refreshing..."), indicator: "blue" }, 3);
		setTimeout(() => location.reload(), 600);
	}

	setTimeout(check, 1500);
	setInterval(check, 60000);
	document.addEventListener("visibilitychange", () => { if (!document.hidden) check(); });
	window.addEventListener("focus", check);
})();
