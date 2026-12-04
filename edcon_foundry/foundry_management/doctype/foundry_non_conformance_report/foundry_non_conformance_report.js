// Copyright (c) 2026, EDCons Castings and contributors
frappe.ui.form.on("Foundry Non Conformance Report", {
	refresh(frm) {
		edcon_foundry.status_indicator(frm);
		if (frm.doc.heat) frm.add_custom_button(__("Affected lots"), () => edcon_foundry.show_trace(frm.doc.heat));
	},
});
