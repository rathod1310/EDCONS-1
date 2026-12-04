// Copyright (c) 2026, EDCons Castings and contributors
frappe.ui.form.on("Foundry Pattern Register", {
	refresh(frm) {
		edcon_foundry.status_indicator(frm);
		if (!frm.is_new()) edcon_foundry.scan_link(frm);
		if (frm.doc.max_life_moulds) {
			frm.dashboard.add_progress(__("Pattern life used"), Math.round((frm.doc.usage_count || 0) / frm.doc.max_life_moulds * 100));
		}
	},
});
