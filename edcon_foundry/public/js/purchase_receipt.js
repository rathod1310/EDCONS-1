frappe.ui.form.on("Purchase Receipt", {
	refresh(frm) {
		if (frm.doc.docstatus === 1) {
			frm.add_custom_button(__("Inward QC"), () => frappe.set_route("List", "Foundry RM Inspection", { purchase_receipt: frm.doc.name }), __("View"));
		}
	},
});
