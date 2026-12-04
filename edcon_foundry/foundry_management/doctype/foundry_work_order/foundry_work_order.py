# Copyright (c) 2026, EDCons Castings and contributors
"""Foundry Work Order.

ERPNext's standard Work Order back-flushes raw materials from a fixed BOM. In a foundry the
charge mix (pig iron / scrap / returns / alloys) changes every heat, so raw materials are NOT
in any BOM. Instead:
  * raw materials are consumed by the Heat (Melting Completed)  -> Molten Metal (kg, batch = heat)
  * this Work Order consumes molten metal at shakeout (actual poured kg)  -> castings
All progress figures below are recomputed from submitted source documents, so they are always
correct after cancel / amend (idempotent).
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, flt

from edcon_foundry.utils.common import check_pattern, get_product_spec, settings


class FoundryWorkOrder(Document):
	def validate(self):
		self.apply_specification()
		self.validate_grade()
		self.pattern_status = check_pattern(self.pattern, throw=False) if self.pattern else ""
		for row in self.additional_patterns:
			row.pattern_status = check_pattern(row.pattern, throw=False)
		for i, op in enumerate(self.operations, 1):
			op.sequence = i
		if self.sales_order and self.sales_order_item and not self.selling_rate:
			self.selling_rate = frappe.db.get_value("Sales Order Item", self.sales_order_item, "rate")
		if self.docstatus == 0:
			self.status = "Draft"
		self.pending_qty = flt(self.qty) - flt(self.final_approved_qty)

	def apply_specification(self):
		if not self.product_spec:
			self.product_spec = get_product_spec(self.item_code, self.customer, self.marking)
		if not self.product_spec:
			frappe.throw(
				_("No Foundry Product Specification found for {0}. Create one (grade, weights, route, tests) first.")
				.format(frappe.bold(self.item_code))
			)
		spec = frappe.get_cached_doc("Foundry Product Specification", self.product_spec)
		self.metal_grade = self.metal_grade or spec.metal_grade
		self.casting_weight = self.casting_weight or spec.casting_weight
		self.pour_weight_per_pc = self.pour_weight_per_pc or spec.pour_weight
		self.pattern = self.pattern or spec.default_pattern or self.suggest_pattern()
		self.estimated_cost_per_pc = self.estimated_cost_per_pc or spec.estimated_cost_per_pc
		if self.is_new() or self.docstatus == 0:
			for f in ("req_heat_treatment", "req_qtm", "req_load_test", "req_painting", "req_dimensional",
					  "visual_after_shakeout"):
				# a requirement from the sales order may only ADD to the spec, never remove it
				self.set(f, cint(self.get(f)) or cint(spec.get(f)))
			if not self.operations:
				for step in spec.route:
					self.append("operations", {
						"operation": step.operation, "workstation": step.workstation,
						"visual_qc_after": step.visual_qc_after, "status": "Pending",
					})

	def suggest_pattern(self):
		filters = {"item_code": self.item_code, "status": "Active", "condition": ["!=", "Damaged"]}
		for f in ({"customer": self.customer, "marking": self.marking}, {"customer": self.customer}, {}):
			p = frappe.db.get_value("Foundry Pattern Register", {**filters, **{k: v for k, v in f.items() if v}}, "name")
			if p:
				return p

	def validate_grade(self):
		spec_grade = frappe.db.get_value("Foundry Product Specification", self.product_spec, "metal_grade")
		if spec_grade and self.metal_grade != spec_grade:
			frappe.throw(_("Metal grade {0} differs from the product specification grade {1}").format(
				self.metal_grade, spec_grade))

	def before_submit(self):
		if flt(self.qty) <= 0:
			frappe.throw(_("Quantity must be greater than zero"))
		check_pattern(self.pattern)  # blocks damaged / blocked / expired pattern
		for row in self.additional_patterns:
			check_pattern(row.pattern)
		if not self.operations:
			frappe.msgprint(_("No operations in route - castings go straight from shakeout to Final QC."), alert=True)
		self.status = "Not Started"

	def on_submit(self):
		update_so_item(self.sales_order_item)

	def before_cancel(self):
		for dt in ("Foundry Casting Production Entry", "Foundry Operation Entry", "Foundry Final QC"):
			if frappe.db.exists(dt, {"work_order": self.name, "docstatus": 1}):
				frappe.throw(_("Cancel the submitted {0} records of this work order first").format(dt))

	def on_cancel(self):
		self.db_set("status", "Cancelled")
		update_so_item(self.sales_order_item)

	@frappe.whitelist()
	def stop(self, reason=None):
		frappe.only_for(("Production Planner", "Foundry Administrator"))
		self.db_set("status", "Stopped")
		self.add_comment("Info", _("Stopped: {0}").format(reason or ""))

	@frappe.whitelist()
	def resume(self):
		frappe.only_for(("Production Planner", "Foundry Administrator"))
		update_wo_progress(self.name)


# ------------------------------------------------------------------ progress engine
def _sum(sql, params):
	r = frappe.db.sql(sql, params)
	return flt(r[0][0]) if r and r[0][0] else 0


def update_wo_progress(name):
	"""Recompute every progress / costing figure of a Foundry Work Order from source documents."""
	if not name:
		return
	wo = frappe.get_doc("Foundry Work Order", name)
	p = (name,)
	wo.moulds_poured = cint(_sum("""select sum(d.moulds_poured) from `tabFoundry Pouring Detail` d
		join `tabFoundry Pouring Entry` p on p.name=d.parent where p.docstatus=1 and d.work_order=%s""", p))
	wo.poured_weight = _sum("""select sum(d.pour_weight) from `tabFoundry Pouring Detail` d
		join `tabFoundry Pouring Entry` p on p.name=d.parent where p.docstatus=1 and d.work_order=%s""", p)
	cast = frappe.db.sql("""select sum(good_qty), sum(rejected_qty), sum(metal_cost), sum(scrap_value)
		from `tabFoundry Casting Production Entry` where docstatus=1 and work_order=%s""", p)[0]
	wo.cast_good_qty, wo.cast_rejected_qty = flt(cast[0]), flt(cast[1])
	wo.metal_cost, wo.scrap_credit = flt(cast[2]), flt(cast[3])

	vis = {}
	for r in frappe.db.sql("""select stage, ifnull(operation,''), sum(inspected_qty), sum(passed_qty),
			sum(rework_qty), sum(rejected_qty), sum(hold_qty)
		from `tabFoundry Visual Inspection` where docstatus=1 and work_order=%s group by stage, operation""", p):
		vis[(r[0], r[1])] = {"inspected": flt(r[2]), "passed": flt(r[3]), "rework": flt(r[4]),
							 "rejected": flt(r[5]), "hold": flt(r[6])}
	sh = vis.get(("After Shakeout", ""), {})
	wo.shakeout_qc_passed_qty = flt(sh.get("passed"))

	ops = {}
	for r in frappe.db.sql("""select operation, sum(case when is_rework=1 then 0 else input_qty end),
			sum(accepted_qty), sum(rejected_qty),
			sum(rework_qty), sum(consumable_cost)
		from `tabFoundry Operation Entry` where docstatus=1 and work_order=%s group by operation""", p):
		ops[r[0]] = [flt(x) for x in r[1:]]

	prev_output = wo.shakeout_qc_passed_qty if cint(wo.visual_after_shakeout) else wo.cast_good_qty
	process_rejected = flt(sh.get("rejected"))
	consumable_cost = 0
	for row in wo.operations:
		inp, acc, rej, rwk, cc = ops.get(row.operation, [0, 0, 0, 0, 0])
		v = vis.get(("After Operation", row.operation), {})
		row.input_qty, row.accepted_qty, row.rejected_qty = inp, acc, rej
		row.rework_qty = rwk + flt(v.get("rework"))
		row.qc_passed_qty = flt(v.get("passed"))
		row.available_qty = max(0, flt(prev_output) + row.rework_qty - inp)
		process_rejected += rej + flt(v.get("rejected"))
		consumable_cost += cc
		out = row.qc_passed_qty if cint(row.visual_qc_after) else row.accepted_qty
		if inp <= 0:
			row.status = "Pending"
		elif row.available_qty <= 0 and flt(prev_output) >= flt(wo.qty) - flt(wo.cast_rejected_qty):
			row.status = "Completed"
		else:
			row.status = "In Progress"
		prev_output = out
	wo.process_rejected_qty = process_rejected
	wo.consumable_cost = consumable_cost

	fq = frappe.db.sql("""select sum(approved_qty), sum(rejected_qty) from `tabFoundry Final QC`
		where docstatus=1 and work_order=%s""", p)[0]
	wo.final_approved_qty, wo.final_rejected_qty = flt(fq[0]), flt(fq[1])
	wo.packed_qty = _sum("""select sum(i.qty) from `tabFoundry Packing Item` i join `tabFoundry Packing Entry` e
		on e.name=i.parent where e.docstatus=1 and i.work_order=%s""", p)
	wo.delivered_qty = _sum("""select sum(dni.qty) from `tabDelivery Note Item` dni
		join `tabDelivery Note` dn on dn.name=dni.parent
		join `tabBatch` b on b.name=dni.batch_no
		where dn.docstatus=1 and dn.is_return=0 and b.fdy_work_order=%s""", p)
	wo.pending_qty = max(0, flt(wo.qty) - flt(wo.final_approved_qty))

	# ---- costing
	s = settings()
	wo.labour_cost = _sum("""select sum(labour_amount) from `tabFoundry Labour Production Entry`
		where docstatus=1 and work_order=%s""", p)
	testing = 0
	if flt(s.testing_cost_per_heat):
		for heat, wt in frappe.db.sql("""select p.heat, sum(d.pour_weight) from `tabFoundry Pouring Detail` d
				join `tabFoundry Pouring Entry` p on p.name=d.parent
				where p.docstatus=1 and d.work_order=%s group by p.heat""", p):
			total = flt(frappe.db.get_value("Foundry Heat Register", heat, "total_pouring_weight"))
			if total:
				testing += flt(s.testing_cost_per_heat) * flt(wt) / total
	wo.overhead_cost = flt(s.overhead_rate_per_kg) * flt(wo.poured_weight) + testing
	wo.rejection_cost = 0
	if flt(wo.cast_good_qty) + flt(wo.cast_rejected_qty):
		per_pc_metal = (flt(wo.metal_cost) - flt(wo.scrap_credit)) / max(flt(wo.cast_good_qty), 1)
		wo.rejection_cost = per_pc_metal * (flt(wo.process_rejected_qty) + flt(wo.final_rejected_qty))
	wo.total_actual_cost = (flt(wo.metal_cost) - flt(wo.scrap_credit) + flt(wo.labour_cost)
							+ flt(wo.consumable_cost) + flt(wo.overhead_cost))
	good = flt(wo.final_approved_qty) or flt(wo.cast_good_qty)
	wo.actual_cost_per_pc = flt(wo.total_actual_cost) / good if good else 0
	if flt(wo.selling_rate) and wo.actual_cost_per_pc:
		wo.margin_per_pc = flt(wo.selling_rate) - flt(wo.actual_cost_per_pc)
		wo.margin_pct = wo.margin_per_pc / flt(wo.selling_rate) * 100
	else:
		wo.margin_per_pc = wo.margin_pct = 0

	if wo.docstatus == 1 and wo.status not in ("Stopped", "Cancelled"):
		if flt(wo.final_approved_qty) >= flt(wo.qty):
			wo.status = "Completed"
		elif wo.moulds_poured or wo.cast_good_qty:
			wo.status = "In Progress"
		else:
			wo.status = "Not Started"

	wo.db_update()
	for row in wo.operations:
		row.db_update()
	wo.notify_update()
	if wo.sales_order_item:
		frappe.db.set_value("Sales Order Item", wo.sales_order_item, "fdy_actual_cost",
							wo.actual_cost_per_pc, update_modified=False)


def update_so_item(so_item):
	if not so_item or not frappe.db.exists("Sales Order Item", so_item):
		return
	planned = _sum("""select sum(qty) from `tabFoundry Work Order` where docstatus=1 and sales_order_item=%s""",
				   (so_item,))
	frappe.db.set_value("Sales Order Item", so_item, "fdy_planned_qty", planned, update_modified=False)
	so = frappe.db.get_value("Sales Order Item", so_item, "parent")
	rows = frappe.db.sql("""select sum(qty), sum(ifnull(fdy_planned_qty,0)) from `tabSales Order Item`
		where parent=%s""", so)[0]
	status = "Not Planned"
	if flt(rows[1]) >= flt(rows[0]):
		status = "Planned"
	elif flt(rows[1]) > 0:
		status = "Partially Planned"
	frappe.db.set_value("Sales Order", so, "fdy_production_status", status, update_modified=False)


# ------------------------------------------------------------------ availability API
def stage_output(wo, operation=None):
	"""Quantity that has finished `operation` (and its visual QC if mandatory)."""
	if not operation:
		return flt(wo.shakeout_qc_passed_qty) if cint(wo.visual_after_shakeout) else flt(wo.cast_good_qty)
	for row in wo.operations:
		if row.operation == operation:
			return flt(row.qc_passed_qty) if cint(row.visual_qc_after) else flt(row.accepted_qty)
	return 0


def final_qc_available(wo):
	last = wo.operations[-1].operation if wo.operations else None
	return max(0, stage_output(wo, last) - flt(wo.final_approved_qty) - flt(wo.final_rejected_qty))


@frappe.whitelist()
def get_availability(work_order, operation=None, stage=None):
	wo = frappe.get_doc("Foundry Work Order", work_order)
	wo.check_permission("read")
	if stage == "After Shakeout":
		insp = _sum("""select sum(inspected_qty - rework_qty) from `tabFoundry Visual Inspection`
			where docstatus=1 and work_order=%s and stage='After Shakeout'""", (work_order,))
		return max(0, flt(wo.cast_good_qty) - insp)
	if stage == "After Operation" and operation:
		insp = _sum("""select sum(inspected_qty) from `tabFoundry Visual Inspection`
			where docstatus=1 and work_order=%s and stage='After Operation' and operation=%s""", (work_order, operation))
		row = next((r for r in wo.operations if r.operation == operation), None)
		return max(0, flt(row.accepted_qty) - insp) if row else 0
	if stage == "Final":
		return final_qc_available(wo)
	if operation:
		row = next((r for r in wo.operations if r.operation == operation), None)
		return flt(row.available_qty) if row else 0
	return final_qc_available(wo)


@frappe.whitelist()
def get_batches(work_order):
	"""Casting batches (heat-wise) of this work order with their stock by warehouse."""
	s = settings()
	out = []
	for b in frappe.get_all("Batch", filters={"fdy_work_order": work_order},
							fields=["name", "fdy_heat", "fdy_qc_status", "item"]):
		from edcon_foundry.utils.common import batch_qty

		b.wip_qty = batch_qty(b.name, s.wh_casting_wip, b.item)
		b.fg_qty = batch_qty(b.name, s.wh_finished_goods, b.item)
		out.append(b)
	return out
