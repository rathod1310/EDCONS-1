// Copyright (c) 2026, EDCons Castings and contributors
frappe.ui.form.on("Foundry Heat QC", {
	setup(frm) {
		frm.set_query("heat", () => ({ filters: { status: ["in", ["Heat QC Pending", "Heat QC Rejected"]] } }));
		frm.set_query("spectrometer", () => ({ filters: { equipment_type: "Spectrometer", status: "Active" } }));
	},
	heat(frm) {
		if (frm.doc.heat) frm.call("load_limits").then(() => frm.refresh_field("readings"));
	},
	refresh(frm) {
		edcon_foundry.status_indicator(frm, "auto_result");
		frm.toggle_display("override_reason", frm.doc.auto_result === "Out of Spec");
	},
	auto_result(frm) { frm.toggle_display("override_reason", frm.doc.auto_result === "Out of Spec"); },
});
