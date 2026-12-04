// EDCons Foundry – shared desk helpers
frappe.provide("edcon_foundry");

edcon_foundry.batch_query = function (frm, field, wo_field) {
	frm.set_query(field || "batch_no", () => ({
		filters: { fdy_work_order: frm.doc[wo_field || "work_order"] || "__none__" },
	}));
};

edcon_foundry.open_wo_query = function (frm, field, extra) {
	frm.set_query(field || "work_order", () => ({
		filters: Object.assign({ docstatus: 1, status: ["in", ["Not Started", "In Progress"]] }, extra || {}),
	}));
};

edcon_foundry.status_indicator = function (frm, field) {
	const v = frm.doc[field || "status"];
	if (!v) return;
	const color = /Approved|Passed|Completed|Closed|Ready|Pass/.test(v) ? "green"
		: /Rejected|Failed|Blocked|Fail/.test(v) ? "red" : /Pending|Hold/.test(v) ? "orange" : "blue";
	frm.page.set_indicator(__(v), color);
};

edcon_foundry.show_trace = function (heat) {
	frappe.set_route("query-report", "Foundry Heat Traceability", { heat });
};

edcon_foundry.scan_link = function (frm) {
	frm.add_custom_button(__("Shop-floor view"), () => {
		window.open(`/foundry/scan?code=${encodeURIComponent(frm.doctype + "::" + frm.doc.name)}`);
	}, __("View"));
};

// Every "Datetime" default Now on mobile; and a tiny helper to fetch availability
edcon_foundry.availability = function (frm, args, target) {
	if (!frm.doc.work_order) return;
	frappe.call("edcon_foundry.foundry_management.doctype.foundry_work_order.foundry_work_order.get_availability",
		Object.assign({ work_order: frm.doc.work_order }, args)).then(r => frm.set_value(target || "available_qty", r.message || 0));
};
