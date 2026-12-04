// Copyright (c) 2026, EDCons Castings and contributors
frappe.ui.form.on("Foundry Mould Inspection", {
	setup(frm) {
		frm.set_query("heat", () => ({ filters: { status: ["in", ["Ready for Pouring", "Pouring In Progress", "Heat QC Pending"]] } }));
		frm.set_query("work_order", () => ({ filters: { docstatus: 1, status: ["in", ["Not Started", "In Progress"]] } }));
	},
	refresh(frm) { edcon_foundry.status_indicator(frm, "result"); },
});
