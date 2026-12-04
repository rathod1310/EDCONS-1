// Copyright (c) 2026, EDCons Castings and contributors
frappe.ui.form.on("Foundry Sand Recovery Entry", {
	refresh(frm) {
		if (frm.doc.docstatus === 1 && frm.doc.sand_test_result === "Pending") {
			frm.add_custom_button(__("Approve Sand"), () => frm.call("approve_sand", { result: "Approved" }).then(() => frm.reload_doc()));
			frm.add_custom_button(__("Reject Sand"), () => frm.call("approve_sand", { result: "Rejected" }).then(() => frm.reload_doc()));
		}
	},
});
