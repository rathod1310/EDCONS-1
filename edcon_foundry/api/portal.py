"""APIs behind the shop-floor web pages (/foundry, /foundry/scan).

All endpoints need a logged-in user and respect standard DocType permissions."""

import frappe
from frappe import _
from frappe.utils import flt, nowdate

from edcon_foundry.utils.common import batch_qty, settings

FOUNDRY_ROLES = {
	"Foundry Administrator", "Management Owner", "Production Planner", "Store Manager", "Raw Material QC Inspector",
	"Melting Operator", "Furnace Supervisor", "Heat QC Inspector", "Pouring Operator", "Production Supervisor",
	"Grinding Supervisor", "Labour Supervisor", "QTM Testing Operator", "Load Testing Inspector",
	"Visual QC Inspector", "Final QC Manager", "Packing Operator", "Dispatch Manager", "System Manager",
}


def has_app_permission():
	return frappe.session.user == "Administrator" or bool(FOUNDRY_ROLES & set(frappe.get_roles()))


def _require_login():
	if frappe.session.user == "Guest":
		frappe.throw(_("Please log in"), frappe.PermissionError)
	if not has_app_permission():
		frappe.throw(_("You do not have a foundry role"), frappe.PermissionError)


def _parse(code):
	code = (code or "").strip()
	if "code=" in code:
		code = code.split("code=", 1)[1]
	from urllib.parse import unquote

	code = unquote(code)
	if "::" in code:
		dt, name = code.split("::", 1)
		return dt, name
	# bare names: guess by prefix / existence
	for dt in ("Foundry Heat Register", "Batch", "Foundry Work Order", "Foundry Pattern Register",
			   "Foundry Test Bar Register", "Foundry Packing Entry"):
		if frappe.db.exists(dt, code):
			return dt, code
	pkg = frappe.db.get_value("Foundry Packing Item", {"package_no": code}, "parent")
	if pkg:
		return "Foundry Packing Item", code
	return None, code


@frappe.whitelist()
def scan(code):
	"""Resolve any foundry QR / barcode into a status card."""
	_require_login()
	dt, name = _parse(code)
	if not dt:
		frappe.throw(_("Nothing found for '{0}'").format(name))
	if dt == "Foundry Packing Item":
		row = frappe.db.get_value("Foundry Packing Item", {"package_no": name}, ["parent", "batch_no", "qty", "item_code"], as_dict=True)
		card = batch_card(row.batch_no)
		card["title"] = f"Package {name}"
		card["facts"].insert(0, ["Package Qty", row.qty])
		card["facts"].insert(1, ["Packing Entry", row.parent])
		return card
	frappe.has_permission(dt, "read", name, throw=True)
	if dt == "Batch":
		return batch_card(name)
	if dt == "Foundry Work Order":
		return wo_card(name)
	if dt == "Foundry Heat Register":
		return heat_card(name)
	if dt == "Foundry Pattern Register":
		p = frappe.get_doc(dt, name)
		return {"doctype": dt, "name": name, "title": f"Pattern {p.pattern_name}", "status": p.status,
				"facts": [["Product", p.item_code], ["Customer", p.customer], ["Ownership", p.ownership],
						  ["Condition", p.condition], ["Moulds made", p.usage_count], ["Rated life", p.max_life_moulds],
						  ["Location", p.location], ["Last used", p.last_used_date]],
				"actions": []}
	if dt == "Foundry Test Bar Register":
		t = frappe.get_doc(dt, name)
		return {"doctype": dt, "name": name, "title": f"Test Bar {name}", "status": t.test_status,
				"facts": [["Heat", t.heat], ["Grade", t.metal_grade], ["Preparation", t.preparation_status],
						  ["Latest test", t.latest_test]],
				"actions": [{"label": "Record QTM result", "route": f"/app/foundry-qtm-test-result/new?test_bar={name}"}]}
	return {"doctype": dt, "name": name, "title": f"{dt} {name}", "facts": [], "actions": []}


def heat_card(name):
	h = frappe.get_doc("Foundry Heat Register", name)
	nxt = {
		"Draft": ("Prepare charge", f"/app/foundry-heat-register/{name}"),
		"Charge Prepared": ("Start melting", f"/app/foundry-heat-register/{name}"),
		"Melting In Progress": ("Complete melting", f"/app/foundry-heat-register/{name}"),
		"Heat QC Pending": ("Record Heat QC", f"/app/foundry-heat-qc/new?heat={name}"),
		"Heat QC Rejected": ("Re-test after correction", f"/app/foundry-heat-qc/new?heat={name}"),
		"Ready for Pouring": ("Record pouring", f"/app/foundry-pouring-entry/new?heat={name}"),
		"Pouring In Progress": ("Record pouring", f"/app/foundry-pouring-entry/new?heat={name}"),
		"Pouring Completed": ("Close heat", f"/app/foundry-heat-register/{name}"),
	}.get(h.status)
	return {
		"doctype": "Foundry Heat Register", "name": name, "title": f"Heat {name}", "status": h.status,
		"facts": [["Grade", h.metal_grade], ["Furnace", h.furnace], ["Date / Shift", f"{h.production_date} / {h.shift or '-'}"],
				  ["Charge kg", flt(h.total_charge_weight)], ["Molten kg", flt(h.actual_molten_weight)],
				  ["Recovery %", flt(h.metal_recovery_pct, 2)], ["Poured kg", flt(h.total_pouring_weight)],
				  ["Heat QC", h.heat_qc_status], ["QTM", h.mech_test_status], ["Cost / kg", flt(h.cost_per_kg, 2)]],
		"rows": [{"Work Order": a.work_order, "Product": a.item_code, "Marking": a.marking, "Poured kg": a.actual_pouring_weight,
				  "Good pcs": a.actual_casting_qty} for a in h.allocations],
		"actions": [{"label": nxt[0], "route": nxt[1]}] if nxt else [],
	}


def wo_card(name):
	wo = frappe.get_doc("Foundry Work Order", name)
	current = next((r for r in wo.operations if r.status != "Completed"), None)
	pending_qc = []
	if wo.visual_after_shakeout and flt(wo.cast_good_qty) > flt(wo.shakeout_qc_passed_qty):
		pending_qc.append("Visual after shakeout")
	for r in wo.operations:
		if r.visual_qc_after and flt(r.accepted_qty) > flt(r.qc_passed_qty) + flt(r.rework_qty):
			pending_qc.append(f"Visual after {r.operation}")
	return {
		"doctype": "Foundry Work Order", "name": name, "title": f"{wo.item_code} – Marking {wo.marking or '-'}",
		"status": wo.status,
		"facts": [["Customer", wo.customer], ["Sales Order", wo.sales_order], ["Qty", wo.qty], ["Grade", wo.metal_grade],
				  ["Method", wo.production_method], ["Pattern", wo.pattern], ["Good castings", wo.cast_good_qty],
				  ["Rejected", flt(wo.cast_rejected_qty) + flt(wo.process_rejected_qty) + flt(wo.final_rejected_qty)],
				  ["Final QC approved", wo.final_approved_qty], ["Packed / Delivered", f"{wo.packed_qty} / {wo.delivered_qty}"],
				  ["Current operation", current.operation if current else "Final QC"],
				  ["Pending QC", ", ".join(pending_qc) or "None"]],
		"rows": [{"Seq": r.sequence, "Operation": r.operation, "Available": r.available_qty, "Done OK": r.accepted_qty,
				  "Rejected": r.rejected_qty, "QC passed": r.qc_passed_qty if r.visual_qc_after else "-", "Status": r.status}
				 for r in wo.operations],
		"batches": frappe.get_all("Batch", {"fdy_work_order": name}, ["name", "fdy_heat", "fdy_qc_status"]),
		"operations": [r.operation for r in wo.operations],
		"actions": [],
	}


def batch_card(batch):
	b = frappe.get_doc("Batch", batch)
	if not b.get("fdy_work_order"):
		s = settings()
		facts = [["Item", b.item], ["QC status", b.get("fdy_qc_status")], ["Heat", b.get("fdy_heat")],
				 ["Grade", b.get("fdy_metal_grade")], ["Reuse approved", "Yes" if b.get("fdy_reuse_approved") else "No"],
				 ["In RM Store", batch_qty(batch, s.wh_rm_store, b.item)], ["In QC Hold", batch_qty(batch, s.wh_rm_qc_hold, b.item)],
				 ["In Scrap Yard", batch_qty(batch, s.wh_scrap_yard, b.item)]]
		return {"doctype": "Batch", "name": batch, "title": f"Batch {batch}", "status": b.get("fdy_qc_status"),
				"facts": facts, "actions": []}
	card = wo_card(b.fdy_work_order)
	s = settings()
	card.update({"doctype": "Batch", "name": batch, "batch": batch, "work_order": b.fdy_work_order,
				 "title": f"Lot {batch}", "status": b.get("fdy_qc_status")})
	card["facts"][0:0] = [["Heat", b.fdy_heat], ["Marking", b.get("fdy_marking")],
						  ["In WIP", batch_qty(batch, s.wh_casting_wip, b.item)],
						  ["In Finished Goods", batch_qty(batch, s.wh_finished_goods, b.item)],
						  ["Rejected", batch_qty(batch, s.wh_rejected_castings, b.item)]]
	card["can_record"] = True
	return card


@frappe.whitelist(methods=["POST"])
def record_operation(batch, operation, input_qty, accepted_qty=0, rejected_qty=0, rework_qty=0,
					 employee=None, reject_defect=None, submit=0):
	"""Mobile quick entry: batch already identifies WO, product, marking, heat - operator types only numbers."""
	_require_login()
	wo = frappe.db.get_value("Batch", batch, "fdy_work_order")
	if not wo:
		frappe.throw(_("Batch {0} is not a casting lot").format(batch))
	doc = frappe.get_doc({
		"doctype": "Foundry Operation Entry", "work_order": wo, "batch_no": batch, "operation": operation,
		"input_qty": flt(input_qty), "accepted_qty": flt(accepted_qty), "rejected_qty": flt(rejected_qty),
		"rework_qty": flt(rework_qty), "reject_defect": reject_defect or None, "posting_date": nowdate(),
	})
	if employee:
		doc.append("workers", {"worker_type": "Employee", "employee": employee, "completed_qty": flt(input_qty),
							   "accepted_qty": flt(accepted_qty) or flt(input_qty), "rejected_qty": flt(rejected_qty)})
	doc.insert()  # permission checked
	if int(submit):
		doc.submit()
	return {"name": doc.name, "docstatus": doc.docstatus}


@frappe.whitelist(methods=["POST"])
def record_visual(batch, stage, inspected_qty, passed_qty=0, rework_qty=0, rejected_qty=0, operation=None, defect=None):
	_require_login()
	wo = frappe.db.get_value("Batch", batch, "fdy_work_order")
	doc = frappe.get_doc({"doctype": "Foundry Visual Inspection", "work_order": wo, "batch_no": batch, "stage": stage,
						  "operation": operation or None, "inspected_qty": flt(inspected_qty), "passed_qty": flt(passed_qty),
						  "rework_qty": flt(rework_qty), "rejected_qty": flt(rejected_qty)})
	bad = flt(rework_qty) + flt(rejected_qty)
	if bad and defect:
		doc.append("defects", {"defect": defect, "qty": bad, "disposition": "Reject" if flt(rejected_qty) else "Rework"})
	doc.insert()
	return {"name": doc.name}


@frappe.whitelist()
def home_counts():
	_require_login()
	c = frappe.db.count
	return {
		"rm_qc": c("Foundry RM Inspection", {"docstatus": 0}),
		"melting": c("Foundry Heat Register", {"status": ["in", ["Charge Prepared", "Melting In Progress"]]}),
		"heat_qc": c("Foundry Heat Register", {"status": ["in", ["Heat QC Pending", "Heat QC Rejected"]]}),
		"pouring": c("Foundry Heat Register", {"status": ["in", ["Ready for Pouring", "Pouring In Progress"]]}),
		"to_close": c("Foundry Heat Register", {"status": "Pouring Completed"}),
		"wo_open": c("Foundry Work Order", {"status": ["in", ["Not Started", "In Progress"]]}),
		"qtm": c("Foundry Test Bar Register", {"test_status": ["in", ["Pending", "Retest"]]}),
		"ncr": c("Foundry Non Conformance Report", {"docstatus": 0}),
		"labour": c("Foundry Labour Production Entry", {"docstatus": 0}),
		"pack": c("Batch", {"fdy_qc_status": "Approved", "fdy_work_order": ["is", "set"]}),
	}


@frappe.whitelist()
def defects():
	return frappe.get_all("Foundry Defect Master", ["name", "defect_name"], order_by="defect_name")


@frappe.whitelist()
def my_employee():
	return frappe.db.get_value("Employee", {"user_id": frappe.session.user}, "name")
