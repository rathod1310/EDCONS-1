// Copyright (c) 2026, EDCons Castings and contributors
frappe.ui.form.on("Foundry Work Order", {
	setup(frm) {
		frm.set_query("product_spec", () => ({ filters: { item_code: frm.doc.item_code, enabled: 1 } }));
		frm.set_query("pattern", () => ({ filters: { item_code: frm.doc.item_code, status: "Active" } }));
		frm.set_query("sales_order", () => ({ filters: { docstatus: 1 } }));
	},
	refresh(frm) {
		edcon_foundry.status_indicator(frm);
		if (frm.doc.docstatus !== 1) return;
		const nb = (l, dt, v) => frm.add_custom_button(l, () => frappe.new_doc(dt, Object.assign({ work_order: frm.doc.name }, v || {})), __("Record"));
		nb(__("Operation Entry"), "Foundry Operation Entry");
		nb(__("Visual Inspection"), "Foundry Visual Inspection");
		if (frm.doc.req_load_test) nb(__("Load Test"), "Foundry Load Test");
		nb(__("Final QC"), "Foundry Final QC");
		frm.add_custom_button(__("Heats"), () => frappe.set_route("List", "Foundry Heat Register", { metal_grade: frm.doc.metal_grade }), __("View"));
		frm.add_custom_button(__("Lots / Batches"), () => frappe.set_route("List", "Batch", { fdy_work_order: frm.doc.name }), __("View"));
		frm.add_custom_button(__("Profitability"), () => frappe.set_route("query-report", "Foundry Work Order Profitability", { work_order: frm.doc.name }), __("View"));
		edcon_foundry.scan_link(frm);
		if (["Not Started", "In Progress"].includes(frm.doc.status)) {
			frm.add_custom_button(__("Stop"), () => frappe.prompt({ fieldname: "reason", fieldtype: "Data", label: __("Reason"), reqd: 1 },
				v => frm.call("stop", v).then(() => frm.reload_doc())), __("Status"));
		}
		if (frm.doc.status === "Stopped") frm.add_custom_button(__("Resume"), () => frm.call("resume").then(() => frm.reload_doc()), __("Status"));
		const pct = frm.doc.qty ? Math.round((frm.doc.final_approved_qty || 0) / frm.doc.qty * 100) : 0;
		frm.dashboard.add_progress(__("Final QC approved"), pct, `${frm.doc.final_approved_qty || 0} / ${frm.doc.qty}`);
	},
});
