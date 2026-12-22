// Payment Entry list: no ID column (the Voucher No and title say which entry it is). Column order: tally_voucher.setup.
frappe.listview_settings["Payment Entry"] = frappe.listview_settings["Payment Entry"] || {};
frappe.listview_settings["Payment Entry"].hide_name_column = true;
