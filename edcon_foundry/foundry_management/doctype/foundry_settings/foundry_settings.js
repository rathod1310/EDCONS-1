// Copyright (c) 2026, EDCons Castings and contributors
frappe.ui.form.on("Foundry Settings", {
	refresh(frm) {
		frm.add_custom_button(__("Setup Foundry Defaults"), () =>
			frm.call("setup_defaults").then(() => frm.reload_doc()));
	},
});
