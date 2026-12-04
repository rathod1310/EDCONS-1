// Copyright (c) 2026, EDCons Castings and contributors
frappe.ui.form.on("Foundry Operation Entry", {
	setup(frm) {
		edcon_foundry.open_wo_query(frm);
		edcon_foundry.batch_query(frm);
	},
	work_order(frm) {
		if (!frm.doc.work_order) return;
		frappe.db.get_doc("Foundry Work Order", frm.doc.work_order).then(wo => {
			const ops = wo.operations.map(o => o.operation);
			frm.set_query("operation", () => ({ filters: { name: ["in", ops] } }));
			const next = wo.operations.find(o => o.available_qty > 0);
			if (next && !frm.doc.operation) frm.set_value("operation", next.operation);
		});
		frappe.db.get_list("Batch", { filters: { fdy_work_order: frm.doc.work_order }, fields: ["name"] }).then(b => {
			if (b.length === 1) frm.set_value("batch_no", b[0].name);
		});
	},
	operation(frm) { edcon_foundry.availability(frm, { operation: frm.doc.operation }); },
	input_qty(frm) {
		if (!frm.doc.accepted_qty) frm.set_value("accepted_qty", (frm.doc.input_qty || 0) - (frm.doc.rejected_qty || 0) - (frm.doc.rework_qty || 0));
	},
	rejected_qty(frm) { frm.set_value("accepted_qty", (frm.doc.input_qty || 0) - (frm.doc.rejected_qty || 0) - (frm.doc.rework_qty || 0)); },
	rework_qty(frm) { frm.trigger("rejected_qty"); },
	refresh(frm) {
		if (frm.doc.docstatus === 1 && frm.doc.work_order) {
			frm.add_custom_button(__("Visual Inspection"), () => frappe.new_doc("Foundry Visual Inspection", {
				work_order: frm.doc.work_order, batch_no: frm.doc.batch_no, stage: "After Operation", operation: frm.doc.operation }));
		}
	},
});
frappe.ui.form.on("Foundry Worker Output", {
	completed_qty(frm, cdt, cdn) {
		const r = locals[cdt][cdn];
		if (!r.accepted_qty) frappe.model.set_value(cdt, cdn, "accepted_qty", r.completed_qty);
	},
});
