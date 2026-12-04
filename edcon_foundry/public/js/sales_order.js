// Sales Order – foundry buttons
frappe.ui.form.on("Sales Order", {
	refresh(frm) {
		if (frm.doc.docstatus !== 1) return;
		frm.add_custom_button(__("Foundry Work Orders"), () => {
			frappe.call("edcon_foundry.foundry_management.doctype.foundry_production_plan.foundry_production_plan.make_work_orders_from_sales_order",
				{ sales_order: frm.doc.name }).then(r => {
				if ((r.message || []).length) frappe.set_route("List", "Foundry Work Order", { sales_order: frm.doc.name });
			});
		}, __("Create"));
		frm.add_custom_button(__("Foundry Packing"), () => frappe.new_doc("Foundry Packing Entry", { sales_order: frm.doc.name }), __("Create"));
		frm.add_custom_button(__("Foundry Work Orders"), () => frappe.set_route("List", "Foundry Work Order", { sales_order: frm.doc.name }), __("View"));
	},
});
frappe.ui.form.on("Sales Order Item", {
	fdy_marking(frm, cdt, cdn) { frappe.model.set_value(cdt, cdn, "fdy_product_spec", null); },
});
