// Copyright (c) 2026, EDCons Castings and contributors
frappe.ui.form.on("Foundry QTM Test Result", {
	setup(frm) {
		frm.set_query("test_machine", () => ({ filters: { equipment_type: "UTM (QTM)", status: "Active" } }));
		frm.set_query("retest_of", () => ({ filters: { heat: frm.doc.heat, result: "Fail", docstatus: 1 } }));
	},
	test_bar(frm) { if (frm.doc.test_bar) setTimeout(() => frm.call("load_requirements").then(() => frm.refresh_field("readings")), 300); },
	refresh(frm) { edcon_foundry.status_indicator(frm, "result"); },
});
