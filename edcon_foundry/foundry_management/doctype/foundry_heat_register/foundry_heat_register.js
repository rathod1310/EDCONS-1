// Copyright (c) 2026, EDCons Castings and contributors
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
