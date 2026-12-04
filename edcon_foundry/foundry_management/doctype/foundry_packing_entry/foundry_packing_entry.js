// Copyright (c) 2026, EDCons Castings and contributors
frappe.ui.form.on("Foundry Packing Entry", {
	setup(frm) {
		frm.set_query("sales_order", () => ({ filters: { docstatus: 1, status: ["not in", ["Closed", "Completed"]] } }));
		frm.set_query("batch_no", "items", () => ({ filters: { fdy_qc_status: "Approved", fdy_sales_order: frm.doc.sales_order } }));
	},
	sales_order(frm) { if (frm.doc.sales_order && !(frm.doc.items || []).length) frm.trigger("get_items"); },
	get_items(frm) { frm.call("get_items").then(() => frm.refresh_fields()); },
	refresh(frm) {
		edcon_foundry.status_indicator(frm);
		if (frm.doc.docstatus === 1) {
			if (!frm.doc.delivery_note) {
				frm.add_custom_button(__("Delivery Note"), () => frm.call("make_delivery_note").then(r =>
					frappe.set_route("Form", "Delivery Note", r.message)), __("Create")).addClass("btn-primary");
			}
			frm.add_custom_button(__("Print QR Labels"), () => frm.print_doc(), __("View"));
		}
	},
});
