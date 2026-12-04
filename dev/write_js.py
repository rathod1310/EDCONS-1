"""Writes the desk form scripts (kept in one place for easy review). Run: python3 dev/write_js.py"""
import os

ROOT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "edcon_foundry")
DT = os.path.join(ROOT, "foundry_management", "doctype")

JS = {}

JS["foundry_settings"] = r"""
frappe.ui.form.on("Foundry Settings", {
	refresh(frm) {
		frm.add_custom_button(__("Setup Foundry Defaults"), () =>
			frm.call("setup_defaults").then(() => frm.reload_doc()));
	},
});
"""

JS["foundry_heat_register"] = r"""
const HEAT = "edcon_foundry.foundry_management.doctype.foundry_heat_register.foundry_heat_register";

frappe.ui.form.on("Foundry Heat Register", {
	setup(frm) {
		frm.set_query("batch_no", "charge", (doc, cdt, cdn) => {
			const row = locals[cdt][cdn];
			return { filters: { item: row.item_code, fdy_qc_status: ["not in", ["Rejected", "Blocked", "Hold", "Pending"]] } };
		});
		frm.set_query("work_order", "allocations", () => ({
			filters: { docstatus: 1, metal_grade: frm.doc.metal_grade, status: ["in", ["Not Started", "In Progress"]] },
		}));
		frm.set_query("furnace", () => ({ filters: { status: "Active" } }));
	},
	refresh(frm) {
		edcon_foundry.status_indicator(frm);
		if (frm.is_new()) return;
		const st = frm.doc.status;
		const btn = (label, fn, primary) => {
			const b = frm.add_custom_button(label, fn);
			if (primary) b.addClass("btn-primary");
		};
		if (st === "Draft" || st === "Charge Prepared") {
			btn(__("Copy Mix from Last Heat"), () => frappe.call(HEAT + ".suggest_charge", { heat: frm.doc.name }).then(() => frm.reload_doc()));
		}
		if (st === "Charge Prepared") btn(__("Start Melting"), () => frm.call("start_melting").then(() => frm.reload_doc()), true);
		if (st === "Melting In Progress") {
			btn(__("Complete Melting (deduct RM)"), () => {
				if (!frm.doc.actual_molten_weight) {
					frappe.prompt([{ fieldname: "w", fieldtype: "Float", label: __("Actual Molten Metal (kg)"), reqd: 1 }],
						v => frm.set_value("actual_molten_weight", v.w).then(() => frm.save()).then(() => complete(frm)),
						__("Tapped weight"));
				} else {
					frm.save().then(() => complete(frm));
				}
			}, true);
		}
		if (["Heat QC Pending", "Heat QC Rejected"].includes(st)) {
			btn(__("Record Heat QC"), () => frappe.new_doc("Foundry Heat QC", { heat: frm.doc.name }), true);
		}
		if (["Ready for Pouring", "Pouring In Progress"].includes(st)) {
			btn(__("Mould Inspection"), () => frappe.new_doc("Foundry Mould Inspection", { heat: frm.doc.name }));
			btn(__("Record Pouring"), () => frappe.new_doc("Foundry Pouring Entry", { heat: frm.doc.name }), true);
		}
		if (["Pouring In Progress", "Pouring Completed"].includes(st)) {
			btn(__("Shakeout / Castings"), () => frappe.new_doc("Foundry Casting Production Entry", { heat: frm.doc.name }));
		}
		if (["Pouring Completed", "Pouring In Progress", "Heat QC Rejected", "Ready for Pouring"].includes(st)) {
			btn(__("Close Heat"), () => close_dialog(frm));
		}
		frm.add_custom_button(__("Test Bars"), () => frappe.set_route("List", "Foundry Test Bar Register", { heat: frm.doc.name }), __("View"));
		frm.add_custom_button(__("Traceability"), () => edcon_foundry.show_trace(frm.doc.name), __("View"));
		edcon_foundry.scan_link(frm);
		if (frm.doc.heat_qc_status === "Rejected") {
			frm.dashboard.set_headline_alert(__("POURING BLOCKED – heat chemistry rejected. Correct and re-test."), "red");
		} else if (frm.doc.mech_test_status === "Failed") {
			frm.dashboard.set_headline_alert(__("QTM FAILED – all castings of this heat are blocked."), "red");
		}
	},
	fetch_charge_batches(frm) {
		if (!frm.doc.metal_grade) return frappe.msgprint(__("Select the metal grade first"));
		frappe.call(HEAT + ".get_approved_batches", { metal_grade: frm.doc.metal_grade }).then(r => {
			const rows = r.message || [];
			if (!rows.length) return frappe.msgprint(__("No approved raw material in the RM store"));
			const d = new frappe.ui.Dialog({
				title: __("Approved batches – enter actual kg charged"),
				size: "large",
				fields: [{ fieldname: "t", fieldtype: "Table", cannot_add_rows: 1, in_place_edit: 1, data: rows.map(x => ({
					item_code: x.item_code, batch_no: x.batch_no, available: x.qty, warehouse: x.warehouse, qty: 0,
				})), fields: [
					{ fieldname: "item_code", label: __("Item"), fieldtype: "Link", options: "Item", in_list_view: 1, read_only: 1 },
					{ fieldname: "batch_no", label: __("Batch"), fieldtype: "Data", in_list_view: 1, read_only: 1 },
					{ fieldname: "available", label: __("Available"), fieldtype: "Float", in_list_view: 1, read_only: 1 },
					{ fieldname: "qty", label: __("Charge Qty"), fieldtype: "Float", in_list_view: 1 },
					{ fieldname: "warehouse", fieldtype: "Data", hidden: 1 },
				] }],
				primary_action_label: __("Add to Charge"),
				primary_action(v) {
					(v.t || []).filter(x => x.qty > 0).forEach(x => {
						frm.add_child("charge", { item_code: x.item_code, batch_no: x.batch_no, warehouse: x.warehouse, qty: x.qty });
					});
					frm.refresh_field("charge");
					d.hide();
					frm.dirty();
				},
			});
			d.show();
		});
	},
	fetch_allocations(frm) {
		frappe.call(HEAT + ".get_open_work_orders", { metal_grade: frm.doc.metal_grade }).then(r => {
			const have = new Set((frm.doc.allocations || []).map(a => a.work_order));
			let left = (frm.doc.actual_molten_weight || frm.doc.planned_charge_weight || 0) -
				(frm.doc.allocations || []).reduce((s, a) => s + (a.allocated_weight || 0), 0);
			(r.message || []).forEach(wo => {
				if (have.has(wo.name)) return;
				const w = left > 0 ? Math.min(left, wo.metal_required) : wo.metal_required;
				left -= w;
				frm.add_child("allocations", { work_order: wo.name, allocated_weight: w, moulds_planned: wo.moulds_required });
			});
			frm.refresh_field("allocations");
			frm.dirty();
		});
	},
});

function complete(frm) {
	frappe.confirm(__("Post raw-material consumption for this heat now? This cannot be repeated."), () =>
		frm.call("complete_melting").then(() => frm.reload_doc()));
}

function close_dialog(frm) {
	const d = new frappe.ui.Dialog({
		title: __("Close heat – metal balance"),
		fields: [
			{ fieldname: "residual_metal_weight", fieldtype: "Float", label: __("Residual metal → pigs / returns (kg)"), default: frm.doc.residual_metal_weight },
			{ fieldname: "recorded_metal_loss", fieldtype: "Float", label: __("Recorded loss: slag / spill (kg)"), default: frm.doc.recorded_metal_loss },
			{ fieldname: "other_accounted_weight", fieldtype: "Float", label: __("Other accounted (kg)"), default: frm.doc.other_accounted_weight },
			{ fieldname: "variance_reason", fieldtype: "Small Text", label: __("Reason (required if variance beyond tolerance)") },
		],
		primary_action_label: __("Close Heat"),
		primary_action(v) {
			frm.call("close_heat", v).then(() => { d.hide(); frm.reload_doc(); });
		},
	});
	d.show();
}

frappe.ui.form.on("Foundry Heat Charge", {
	item_code(frm, cdt, cdn) {
		const r = locals[cdt][cdn];
		if (!r.warehouse) frappe.db.get_single_value("Foundry Settings", "wh_rm_store").then(w => frappe.model.set_value(cdt, cdn, "warehouse", w));
	},
});
"""

JS["foundry_heat_qc"] = r"""
frappe.ui.form.on("Foundry Heat QC", {
	setup(frm) {
		frm.set_query("heat", () => ({ filters: { status: ["in", ["Heat QC Pending", "Heat QC Rejected"]] } }));
		frm.set_query("spectrometer", () => ({ filters: { equipment_type: "Spectrometer", status: "Active" } }));
	},
	heat(frm) {
		if (frm.doc.heat) frm.call("load_limits").then(() => frm.refresh_field("readings"));
	},
	refresh(frm) {
		edcon_foundry.status_indicator(frm, "auto_result");
		frm.toggle_display("override_reason", frm.doc.auto_result === "Out of Spec");
	},
	auto_result(frm) { frm.toggle_display("override_reason", frm.doc.auto_result === "Out of Spec"); },
});
"""

JS["foundry_mould_inspection"] = r"""
frappe.ui.form.on("Foundry Mould Inspection", {
	setup(frm) {
		frm.set_query("heat", () => ({ filters: { status: ["in", ["Ready for Pouring", "Pouring In Progress", "Heat QC Pending"]] } }));
		frm.set_query("work_order", () => ({ filters: { docstatus: 1, status: ["in", ["Not Started", "In Progress"]] } }));
	},
	refresh(frm) { edcon_foundry.status_indicator(frm, "result"); },
});
"""

JS["foundry_pouring_entry"] = r"""
frappe.ui.form.on("Foundry Pouring Entry", {
	setup(frm) {
		frm.set_query("heat", () => ({ filters: { status: ["in", ["Ready for Pouring", "Pouring In Progress"]] } }));
		frm.set_query("work_order", "items", () => ({ filters: { docstatus: 1, metal_grade: frm.doc.metal_grade } }));
	},
	heat(frm) { if (frm.doc.heat && !(frm.doc.items || []).length) frm.trigger("fetch_rows"); },
	fetch_rows(frm) {
		frm.call("fetch_allocations").then(() => frm.refresh_fields());
	},
	refresh(frm) {
		edcon_foundry.status_indicator(frm, "result");
		if (frm.doc.docstatus === 1) {
			frm.add_custom_button(__("Shakeout / Castings"), () => frappe.new_doc("Foundry Casting Production Entry",
				{ heat: frm.doc.heat, pouring_entry: frm.doc.name }));
		}
	},
});
"""

JS["foundry_casting_production_entry"] = r"""
frappe.ui.form.on("Foundry Casting Production Entry", {
	setup(frm) {
		frm.set_query("pouring_entry", () => ({ filters: { heat: frm.doc.heat, docstatus: 1 } }));
		frm.set_query("work_order", () => ({ filters: { docstatus: 1 } }));
	},
	pouring_entry(frm) {
		if (!frm.doc.pouring_entry) return;
		frappe.db.get_doc("Foundry Pouring Entry", frm.doc.pouring_entry).then(pe => {
			const wos = [...new Set(pe.items.map(i => i.work_order))];
			frm.set_query("work_order", () => ({ filters: { name: ["in", wos] } }));
			if (wos.length === 1) frm.set_value("work_order", wos[0]);
		});
	},
	good_qty: calc, rejected_qty: calc,
});
function calc(frm) {
	frm.set_value("total_castings", (frm.doc.good_qty || 0) + (frm.doc.rejected_qty || 0));
	if (frm.doc.rejected_qty && frm.doc.casting_weight) frm.set_value("rejected_scrap_weight", frm.doc.rejected_qty * frm.doc.casting_weight);
}
"""

JS["foundry_operation_entry"] = r"""
frappe.ui.form.on("Foundry Operation Entry", {
	setup(frm) {
		edcon_foundry.open_wo_query(frm);
		edcon_foundry.batch_query(frm);
	},
	work_order(frm) {
		if (!frm.doc.work_order) return;
		frappe.db.get_doc("Foundry Work Order", frm.doc.work_order).then(wo => {
			const ops = wo.operations.map(o => o.operation);
			frm.set_query("operation", () => ({ filters: { name: ["in", ops] } }));
			const next = wo.operations.find(o => o.available_qty > 0);
			if (next && !frm.doc.operation) frm.set_value("operation", next.operation);
		});
		frappe.db.get_list("Batch", { filters: { fdy_work_order: frm.doc.work_order }, fields: ["name"] }).then(b => {
			if (b.length === 1) frm.set_value("batch_no", b[0].name);
		});
	},
	operation(frm) { edcon_foundry.availability(frm, { operation: frm.doc.operation }); },
	input_qty(frm) {
		if (!frm.doc.accepted_qty) frm.set_value("accepted_qty", (frm.doc.input_qty || 0) - (frm.doc.rejected_qty || 0) - (frm.doc.rework_qty || 0));
	},
	rejected_qty(frm) { frm.set_value("accepted_qty", (frm.doc.input_qty || 0) - (frm.doc.rejected_qty || 0) - (frm.doc.rework_qty || 0)); },
	rework_qty(frm) { frm.trigger("rejected_qty"); },
	refresh(frm) {
		if (frm.doc.docstatus === 1 && frm.doc.work_order) {
			frm.add_custom_button(__("Visual Inspection"), () => frappe.new_doc("Foundry Visual Inspection", {
				work_order: frm.doc.work_order, batch_no: frm.doc.batch_no, stage: "After Operation", operation: frm.doc.operation }));
		}
	},
});
frappe.ui.form.on("Foundry Worker Output", {
	completed_qty(frm, cdt, cdn) {
		const r = locals[cdt][cdn];
		if (!r.accepted_qty) frappe.model.set_value(cdt, cdn, "accepted_qty", r.completed_qty);
	},
});
"""

JS["foundry_visual_inspection"] = r"""
frappe.ui.form.on("Foundry Visual Inspection", {
	setup(frm) {
		edcon_foundry.open_wo_query(frm);
		edcon_foundry.batch_query(frm);
	},
	work_order(frm) { frm.trigger("stage"); },
	stage(frm) { edcon_foundry.availability(frm, { stage: frm.doc.stage, operation: frm.doc.operation }); },
	operation(frm) { frm.trigger("stage"); },
	refresh(frm) { edcon_foundry.status_indicator(frm, "result"); },
});
"""

JS["foundry_final_qc"] = r"""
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
"""

JS["foundry_work_order"] = r"""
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
"""

JS["foundry_production_plan"] = r"""
frappe.ui.form.on("Foundry Production Plan", {
	get_items(frm) {
		if (!frm.doc.company) return frappe.msgprint(__("Select company"));
		frm.call("get_items").then(() => frm.refresh_fields());
	},
	refresh(frm) {
		edcon_foundry.status_indicator(frm);
		if (frm.doc.docstatus === 0 && (frm.doc.items || []).length) {
			frm.set_intro(__("Check quantities and patterns, then <b>Submit</b> to approve the plan and release the work orders."), "blue");
		}
	},
});
frappe.ui.form.on("Foundry Production Plan Item", {
	planned_qty(frm, cdt, cdn) {
		const r = locals[cdt][cdn];
		frappe.model.set_value(cdt, cdn, "total_metal_kg", (r.planned_qty || 0) * (r.pour_weight_per_pc || 0));
	},
});
"""

JS["foundry_packing_entry"] = r"""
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
"""

JS["foundry_labour_payment"] = r"""
frappe.ui.form.on("Foundry Labour Payment", {
	get_entries(frm) {
		frm.call("get_entries").then(r => { frm.refresh_fields(); frappe.show_alert(__("{0} entries", [r.message])); });
	},
});
"""

JS["foundry_labour_production_entry"] = r"""
frappe.ui.form.on("Foundry Labour Production Entry", {
	refresh(frm) { edcon_foundry.status_indicator(frm, "payment_status"); },
	operation: fetch_rate, employee: fetch_rate, contractor: fetch_rate, item_code: fetch_rate,
});
function fetch_rate(frm) {
	if (!frm.doc.operation) return;
	frappe.call("edcon_foundry.labour.get_rate_api", { operation: frm.doc.operation, item_code: frm.doc.item_code,
		marking: frm.doc.marking, employee: frm.doc.employee, contractor: frm.doc.contractor, on_date: frm.doc.posting_date })
		.then(r => frm.set_value("rate_per_pc", r.message || 0));
}
"""

JS["foundry_sand_recovery_entry"] = r"""
frappe.ui.form.on("Foundry Sand Recovery Entry", {
	refresh(frm) {
		if (frm.doc.docstatus === 1 && frm.doc.sand_test_result === "Pending") {
			frm.add_custom_button(__("Approve Sand"), () => frm.call("approve_sand", { result: "Approved" }).then(() => frm.reload_doc()));
			frm.add_custom_button(__("Reject Sand"), () => frm.call("approve_sand", { result: "Rejected" }).then(() => frm.reload_doc()));
		}
	},
});
"""

JS["foundry_rm_inspection"] = r"""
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
"""

JS["foundry_qtm_test_result"] = r"""
frappe.ui.form.on("Foundry QTM Test Result", {
	setup(frm) {
		frm.set_query("test_machine", () => ({ filters: { equipment_type: "UTM (QTM)", status: "Active" } }));
		frm.set_query("retest_of", () => ({ filters: { heat: frm.doc.heat, result: "Fail", docstatus: 1 } }));
	},
	test_bar(frm) { if (frm.doc.test_bar) setTimeout(() => frm.call("load_requirements").then(() => frm.refresh_field("readings")), 300); },
	refresh(frm) { edcon_foundry.status_indicator(frm, "result"); },
});
"""

JS["foundry_load_test"] = r"""
frappe.ui.form.on("Foundry Load Test", {
	setup(frm) {
		edcon_foundry.open_wo_query(frm, "work_order", { req_load_test: 1 });
		edcon_foundry.batch_query(frm);
		frm.set_query("test_machine", () => ({ filters: { equipment_type: "Load Testing Machine", status: "Active" } }));
		frm.set_query("retest_of", () => ({ filters: { batch_no: frm.doc.batch_no, result: "Fail", docstatus: 1 } }));
	},
	refresh(frm) { edcon_foundry.status_indicator(frm, "result"); },
});
"""

JS["foundry_test_bar_register"] = r"""
frappe.ui.form.on("Foundry Test Bar Register", {
	refresh(frm) {
		edcon_foundry.status_indicator(frm, "test_status");
		if (!frm.is_new()) {
			frm.add_custom_button(__("Record QTM Result"), () => frappe.new_doc("Foundry QTM Test Result", { test_bar: frm.doc.name }));
			edcon_foundry.scan_link(frm);
		}
	},
});
"""

JS["foundry_non_conformance_report"] = r"""
frappe.ui.form.on("Foundry Non Conformance Report", {
	refresh(frm) {
		edcon_foundry.status_indicator(frm);
		if (frm.doc.heat) frm.add_custom_button(__("Affected lots"), () => edcon_foundry.show_trace(frm.doc.heat));
	},
});
"""

JS["foundry_scrap_recovery_entry"] = r"""
frappe.ui.form.on("Foundry Scrap Recovery Entry", {
	setup(frm) {
		frm.set_query("batch_no", () => ({ filters: { fdy_metal_grade: ["is", "set"], fdy_work_order: ["is", "not set"],
			fdy_reuse_approved: 0 } }));
	},
});
"""

JS["foundry_pattern_register"] = r"""
frappe.ui.form.on("Foundry Pattern Register", {
	refresh(frm) {
		edcon_foundry.status_indicator(frm);
		if (!frm.is_new()) edcon_foundry.scan_link(frm);
		if (frm.doc.max_life_moulds) {
			frm.dashboard.add_progress(__("Pattern life used"), Math.round((frm.doc.usage_count || 0) / frm.doc.max_life_moulds * 100));
		}
	},
});
"""

for name, code in JS.items():
	path = os.path.join(DT, name, name + ".js")
	with open(path, "w") as f:
		f.write("// Copyright (c) 2026, EDCons Castings and contributors\n" + code.lstrip())

# standard doctype client scripts
PUBLIC = os.path.join(ROOT, "public", "js")
os.makedirs(PUBLIC, exist_ok=True)
with open(os.path.join(PUBLIC, "sales_order.js"), "w") as f:
	f.write(r"""// Sales Order – foundry buttons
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
""")
with open(os.path.join(PUBLIC, "purchase_receipt.js"), "w") as f:
	f.write(r"""frappe.ui.form.on("Purchase Receipt", {
	refresh(frm) {
		if (frm.doc.docstatus === 1) {
			frm.add_custom_button(__("Inward QC"), () => frappe.set_route("List", "Foundry RM Inspection", { purchase_receipt: frm.doc.name }), __("View"));
		}
	},
});
""")
with open(os.path.join(PUBLIC, "batch.js"), "w") as f:
	f.write(r"""frappe.ui.form.on("Batch", {
	refresh(frm) {
		if (frm.doc.fdy_heat) frm.add_custom_button(__("Heat Traceability"), () => edcon_foundry.show_trace(frm.doc.fdy_heat));
		if (frm.doc.fdy_work_order) frm.add_custom_button(__("Shop-floor view"), () => window.open(`/foundry/scan?code=Batch::${encodeURIComponent(frm.doc.name)}`));
	},
});
""")
print("js written:", len(JS) + 3)
