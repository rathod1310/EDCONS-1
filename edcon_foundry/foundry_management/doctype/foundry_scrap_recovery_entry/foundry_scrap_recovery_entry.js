// Copyright (c) 2026, EDCons Castings and contributors
frappe.ui.form.on("Foundry Scrap Recovery Entry", {
	setup(frm) {
		frm.set_query("batch_no", () => ({ filters: { fdy_metal_grade: ["is", "set"], fdy_work_order: ["is", "not set"],
			fdy_reuse_approved: 0 } }));
	},
});
