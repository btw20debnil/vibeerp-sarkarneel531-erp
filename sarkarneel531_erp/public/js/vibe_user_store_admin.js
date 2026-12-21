// The User form for a store admin (not a System Manager): only the roles they may give are shown, and the boxes that are
// not theirs to change (store limits, role and module profiles, Select All) are hidden. The server checks the same
// (store_admin.py), this only keeps the screen honest.
frappe.ui.form.on("User", {
	refresh(frm) {
		if (!frappe.user.has_role("Store Admin") || frappe.user.has_role("System Manager")) return;
		["custom_copy_limits_from", "role_profile_name", "role_profiles", "sb_allow_modules", "module_profile", "modules_html", "block_modules"]
			.forEach((f) => frm.fields_dict[f] && frm.set_df_property(f, "hidden", 1));
		frappe.xcall("sarkarneel531_erp.vibe_parts.store_admin.grantable_roles").then((allowed) => {
			const wrap = frm.fields_dict.roles_html && frm.fields_dict.roles_html.wrapper;
			if (!wrap) return;
			const tidy = () => {
				wrap.querySelectorAll(".unit-checkbox").forEach((box) => {
					const input = box.querySelector("input[type=checkbox]");
					const role = (input && input.getAttribute("data-unit")) || box.textContent.trim();
					const show = allowed.includes(role);
					if ((box.style.display === "none") === show) box.style.display = show ? "" : "none";
				});
				wrap.querySelectorAll("button").forEach((b) => {
					if (/select all/i.test(b.textContent) && b.style.display !== "none") b.style.display = "none";
				});
			};
			tidy();
			// the role list is drawn when the tab opens, and again after a save
			if (!wrap.vibe_watch) {
				wrap.vibe_watch = new MutationObserver(tidy);
				wrap.vibe_watch.observe(wrap, { childList: true, subtree: true });
			}
		});
	},
});
