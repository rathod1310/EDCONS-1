// Copyright (c) 2026, EDCons Castings and contributors
frappe.ui.form.on("Foundry RM Inspection", {
	template(frm) { if (frm.doc.template) frm.call("load_template").then(() => frm.refresh_field("readings")); },
	approved_qty(frm) { frm.set_value("rejected_qty", Math.max(0, (frm.doc.received_qty || 0) - (frm.doc.approved_qty || 0))); },
	refresh(frm) {
		edcon_foundry.status_indicator(frm);
		if (frm.doc.docstatus === 0 && !frm.doc.approved_qty && !frm.doc.rejected_qty) {
			frm.add_custom_button(__("Approve All"), () => frm.set_value({ approved_qty: frm.doc.received_qty, rejected_qty: 0 }));
		}
	},
});
