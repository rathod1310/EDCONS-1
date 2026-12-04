// Copyright (c) 2026, EDCons Castings and contributors
frappe.ui.form.on("Foundry Final QC", {
	setup(frm) {
		edcon_foundry.open_wo_query(frm);
		edcon_foundry.batch_query(frm);
	},
	work_order(frm) {
		edcon_foundry.availability(frm, { stage: "Final" });
		frappe.db.get_list("Batch", { filters: { fdy_work_order: frm.doc.work_order }, fields: ["name"] }).then(b => {
			if (b.length === 1) frm.set_value("batch_no", b[0].name);
		});
	},
	batch_no(frm) { frm.trigger("refresh_checklist"); },
	qty_offered(frm) { if (!frm.doc.approved_qty) frm.set_value("approved_qty", frm.doc.qty_offered); frm.trigger("refresh_checklist"); },
	approved_qty(frm) { frm.set_value("rejected_qty", Math.max(0, (frm.doc.qty_offered || 0) - (frm.doc.approved_qty || 0))); },
	dimensional_result: (frm) => frm.trigger("refresh_checklist"),
	marking_verified: (frm) => frm.trigger("refresh_checklist"),
	quantity_verified: (frm) => frm.trigger("refresh_checklist"),
	packing_ready: (frm) => frm.trigger("refresh_checklist"),
	refresh_checklist(frm) {
		if (!frm.doc.work_order || !frm.doc.batch_no || frm.doc.docstatus) return;
		frm.call("build_checklist").then(() => frm.refresh_field("checklist"));
	},
	refresh(frm) {
		edcon_foundry.status_indicator(frm, "decision");
		const bad = (frm.doc.checklist || []).filter(r => r.mandatory && r.status !== "Complete");
		if (!frm.doc.docstatus && bad.length) {
			frm.dashboard.set_headline_alert(__("Approval blocked until complete: {0}", [bad.map(r => r.requirement).join(", ")]), "orange");
		}
		if (frm.doc.docstatus === 1 && frm.doc.approved_qty) {
			frm.add_custom_button(__("Packing"), () => frappe.new_doc("Foundry Packing Entry", { sales_order: frm.doc.sales_order }));
		}
	},
});
