// Copyright (c) 2026, EDCons Castings and contributors
frappe.ui.form.on("Foundry Pouring Entry", {
	setup(frm) {
		frm.set_query("heat", () => ({ filters: { status: ["in", ["Ready for Pouring", "Pouring In Progress"]] } }));
		frm.set_query("work_order", "items", () => ({ filters: { docstatus: 1, metal_grade: frm.doc.metal_grade } }));
	},
	heat(frm) { if (frm.doc.heat && !(frm.doc.items || []).length) frm.trigger("fetch_rows"); },
	fetch_rows(frm) {
		frm.call("fetch_allocations").then(() => frm.refresh_fields());
	},
	refresh(frm) {
		edcon_foundry.status_indicator(frm, "result");
		if (frm.doc.docstatus === 1) {
			frm.add_custom_button(__("Shakeout / Castings"), () => frappe.new_doc("Foundry Casting Production Entry",
				{ heat: frm.doc.heat, pouring_entry: frm.doc.name }));
		}
	},
});
