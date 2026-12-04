// Copyright (c) 2026, EDCons Castings and contributors
frappe.ui.form.on("Foundry Test Bar Register", {
	refresh(frm) {
		edcon_foundry.status_indicator(frm, "test_status");
		if (!frm.is_new()) {
			frm.add_custom_button(__("Record QTM Result"), () => frappe.new_doc("Foundry QTM Test Result", { test_bar: frm.doc.name }));
			edcon_foundry.scan_link(frm);
		}
	},
});
