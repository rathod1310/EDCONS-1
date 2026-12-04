// Copyright (c) 2026, EDCons Castings and contributors
frappe.ui.form.on("Foundry Visual Inspection", {
	setup(frm) {
		edcon_foundry.open_wo_query(frm);
		edcon_foundry.batch_query(frm);
	},
	work_order(frm) { frm.trigger("stage"); },
	stage(frm) { edcon_foundry.availability(frm, { stage: frm.doc.stage, operation: frm.doc.operation }); },
	operation(frm) { frm.trigger("stage"); },
	refresh(frm) { edcon_foundry.status_indicator(frm, "result"); },
});
