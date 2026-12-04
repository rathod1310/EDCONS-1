// Copyright (c) 2026, EDCons Castings and contributors
frappe.ui.form.on("Foundry Load Test", {
	setup(frm) {
		edcon_foundry.open_wo_query(frm, "work_order", { req_load_test: 1 });
		edcon_foundry.batch_query(frm);
		frm.set_query("test_machine", () => ({ filters: { equipment_type: "Load Testing Machine", status: "Active" } }));
		frm.set_query("retest_of", () => ({ filters: { batch_no: frm.doc.batch_no, result: "Fail", docstatus: 1 } }));
	},
	refresh(frm) { edcon_foundry.status_indicator(frm, "result"); },
});
