frappe.ui.form.on("Batch", {
	refresh(frm) {
		if (frm.doc.fdy_heat) frm.add_custom_button(__("Heat Traceability"), () => edcon_foundry.show_trace(frm.doc.fdy_heat));
		if (frm.doc.fdy_work_order) frm.add_custom_button(__("Shop-floor view"), () => window.open(`/foundry/scan?code=Batch::${encodeURIComponent(frm.doc.name)}`));
	},
});
