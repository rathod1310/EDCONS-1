// Copyright (c) 2026, EDCons Castings and contributors
frappe.ui.form.on("Foundry Production Plan", {
	get_items(frm) {
		if (!frm.doc.company) return frappe.msgprint(__("Select company"));
		frm.call("get_items").then(() => frm.refresh_fields());
	},
	refresh(frm) {
		edcon_foundry.status_indicator(frm);
		if (frm.doc.docstatus === 0 && (frm.doc.items || []).length) {
			frm.set_intro(__("Check quantities and patterns, then <b>Submit</b> to approve the plan and release the work orders."), "blue");
		}
	},
});
frappe.ui.form.on("Foundry Production Plan Item", {
	planned_qty(frm, cdt, cdn) {
		const r = locals[cdt][cdn];
		frappe.model.set_value(cdt, cdn, "total_metal_kg", (r.planned_qty || 0) * (r.pour_weight_per_pc || 0));
	},
});
