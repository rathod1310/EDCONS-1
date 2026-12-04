// Copyright (c) 2026, EDCons Castings and contributors
frappe.ui.form.on("Foundry Labour Payment", {
	get_entries(frm) {
		frm.call("get_entries").then(r => { frm.refresh_fields(); frappe.show_alert(__("{0} entries", [r.message])); });
	},
});
