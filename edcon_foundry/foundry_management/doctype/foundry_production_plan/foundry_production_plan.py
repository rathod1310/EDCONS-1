# Copyright (c) 2026, EDCons Castings and contributors
"""Production planning: pending Sales Order lines -> grade-wise heat plan -> Foundry Work Orders.
Submitting the plan = production approval (Production Planner) and releases the work orders."""

import math

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from edcon_foundry.utils.common import batch_qty, check_pattern, get_product_spec, settings, weight_kg

METALLIC = ("Pig Iron", "Steel Scrap", "Internal Reusable Scrap", "Foundry Returns", "Alloy Material", "Metal Additive")


class FoundryProductionPlan(Document):
	@frappe.whitelist()
	def get_items(self):
		cond, params = ["so.docstatus=1", "so.status not in ('Closed','Completed','On Hold')", "so.company=%(company)s"], {"company": self.company}
		if self.from_date:
			cond.append("soi.delivery_date >= %(from_date)s")
			params["from_date"] = self.from_date
		if self.to_date:
			cond.append("soi.delivery_date <= %(to_date)s")
			params["to_date"] = self.to_date
		if self.customer:
			cond.append("so.customer = %(customer)s")
			params["customer"] = self.customer
		rows = frappe.db.sql(f"""select * from (select so.name as sales_order, soi.name as sales_order_item,
				so.customer, soi.item_code, soi.fdy_marking as marking, soi.fdy_metal_grade as metal_grade,
				soi.fdy_production_method as production_method, soi.fdy_pattern as pattern,
				soi.fdy_product_spec as product_spec, soi.delivery_date, soi.fdy_delivery_priority as priority,
				soi.qty - ifnull(soi.delivered_qty,0) - ifnull(soi.fdy_planned_qty,0) as pending
			from `tabSales Order Item` soi join `tabSales Order` so on so.name=soi.parent
			where {' and '.join(cond)}) t where t.pending > 0
			order by field(t.priority,'Urgent','High','Normal'), t.delivery_date""", params, as_dict=True)
		self.set("items", [])
		s = settings()
		for r in rows:
			if not frappe.get_cached_value("Item", r.item_code, "fdy_is_casting") and not r.metal_grade:
				continue
			spec = r.product_spec or get_product_spec(r.item_code, r.customer, r.marking)
			if not spec:
				frappe.msgprint(_("Skipped {0} ({1}): no product specification").format(r.item_code, r.sales_order),
								indicator="orange")
				continue
			sp = frappe.get_cached_doc("Foundry Product Specification", spec)
			grade = r.metal_grade or sp.metal_grade
			if self.metal_grade and grade != self.metal_grade:
				continue
			# approved FG already in stock for this item + marking (not yet reserved by packing)
			fg = 0
			for b in frappe.get_all("Batch", {"item": r.item_code, "fdy_marking": r.marking or "", "fdy_qc_status": "Approved"}, pluck="name"):
				fg += batch_qty(b, s.wh_finished_goods, r.item_code)
			pattern = r.pattern or sp.default_pattern
			plan_qty = max(0, flt(r.pending) - fg)
			self.append("items", {
				"sales_order": r.sales_order, "sales_order_item": r.sales_order_item, "customer": r.customer,
				"item_code": r.item_code, "marking": r.marking, "metal_grade": grade,
				"production_method": r.production_method or sp.default_method, "product_spec": spec,
				"pattern": pattern, "pattern_status": check_pattern(pattern, throw=False) if pattern else "No pattern",
				"pending_qty": r.pending, "fg_stock_qty": fg, "planned_qty": plan_qty,
				"pour_weight_per_pc": sp.pour_weight, "delivery_date": r.delivery_date,
			})
		self.calculate()
		return self

	def validate(self):
		for r in self.items:
			if flt(r.planned_qty) > flt(r.pending_qty) + 0.0001:
				frappe.throw(_("Row {0}: plan qty exceeds pending qty").format(r.idx))
		self.calculate()

	def calculate(self):
		grades = {}
		for r in self.items:
			r.total_metal_kg = flt(r.planned_qty) * flt(r.pour_weight_per_pc)
			grades.setdefault(r.metal_grade, 0)
			grades[r.metal_grade] += r.total_metal_kg
		self.set("grade_summary", [])
		cap = flt(frappe.db.sql("""select max(capacity_kg) from `tabFoundry Furnace Register` where status='Active'""")[0][0])
		rm_kg = approved_rm_kg()
		total_need = 0
		for g, kg in grades.items():
			if not g:
				continue
			yld = flt(frappe.db.get_value("Foundry Metal Grade", g, "expected_yield_pct")) or 94
			charge = kg / (yld / 100)
			total_need += charge
			self.append("grade_summary", {
				"metal_grade": g, "total_metal_kg": kg, "required_charge_kg": charge, "approved_rm_kg": rm_kg,
				"suggested_heats": math.ceil(charge / cap) if cap else 0,
				"rm_status": "OK" if rm_kg >= total_need else f"Short by {flt(total_need - rm_kg, 0)} kg (all grades)",
			})

	def before_submit(self):
		self.items = [r for r in self.items if flt(r.planned_qty) > 0]
		if not self.items:
			frappe.throw(_("Nothing to plan"))
		for r in self.items:
			if r.pattern:
				check_pattern(r.pattern)
			else:
				frappe.throw(_("Row {0}: no pattern for {1}. Register / develop the pattern first.").format(r.idx, r.item_code))
		self.status = "Approved"

	def on_submit(self):
		for r in self.items:
			wo = frappe.get_doc({
				"doctype": "Foundry Work Order", "company": self.company, "sales_order": r.sales_order,
				"sales_order_item": r.sales_order_item, "customer": r.customer, "item_code": r.item_code,
				"marking": r.marking, "qty": r.planned_qty, "metal_grade": r.metal_grade,
				"production_method": r.production_method or "Machine", "product_spec": r.product_spec,
				"pattern": r.pattern, "production_plan": self.name, "target_date": r.delivery_date,
			})
			so_item = frappe.db.get_value("Sales Order Item", r.sales_order_item,
										  ["fdy_req_heat_treatment", "fdy_req_qtm", "fdy_req_load_test", "fdy_req_painting",
										   "fdy_delivery_priority", "fdy_target_production_date"], as_dict=True)
			wo.update({"req_heat_treatment": so_item.fdy_req_heat_treatment, "req_qtm": so_item.fdy_req_qtm,
					   "req_load_test": so_item.fdy_req_load_test, "req_painting": so_item.fdy_req_painting,
					   "priority": so_item.fdy_delivery_priority or "Normal",
					   "target_date": so_item.fdy_target_production_date or r.delivery_date})
			wo.flags.ignore_permissions = True
			wo.insert()
			wo.submit()
			r.db_set("work_order", wo.name)
		frappe.msgprint(_("{0} Foundry Work Orders released").format(len(self.items)), indicator="green")

	def on_cancel(self):
		for r in self.items:
			if r.work_order and frappe.db.get_value("Foundry Work Order", r.work_order, "docstatus") == 1:
				wo = frappe.get_doc("Foundry Work Order", r.work_order)
				wo.flags.ignore_permissions = True
				wo.cancel()
		self.db_set("status", "Cancelled")


def approved_rm_kg():
	s = settings()
	total = 0
	for item, qty in frappe.db.sql("""select b.item_code, b.actual_qty from `tabBin` b join `tabItem` i on i.name=b.item_code
			where b.warehouse=%s and b.actual_qty>0 and i.fdy_material_type in %s""", (s.wh_rm_store, METALLIC)):
		try:
			total += weight_kg(item, qty)
		except Exception:
			pass
	return total


@frappe.whitelist()
def make_work_orders_from_sales_order(sales_order):
	"""Button on Sales Order: draft Foundry Work Orders for every unplanned casting line."""
	frappe.has_permission("Foundry Work Order", "create", throw=True)
	so = frappe.get_doc("Sales Order", sales_order)
	if so.docstatus != 1:
		frappe.throw(_("Submit the Sales Order first"))
	made = []
	for d in so.items:
		pending = flt(d.qty) - flt(d.delivered_qty) - flt(d.get("fdy_planned_qty"))
		drafts = flt(frappe.db.sql("""select sum(qty) from `tabFoundry Work Order` where docstatus=0 and sales_order_item=%s""",
								   d.name)[0][0])
		pending -= drafts
		if pending <= 0:
			continue
		spec = d.get("fdy_product_spec") or get_product_spec(d.item_code, so.customer, d.get("fdy_marking"))
		if not spec:
			continue
		wo = frappe.get_doc({
			"doctype": "Foundry Work Order", "company": so.company, "sales_order": so.name, "sales_order_item": d.name,
			"customer": so.customer, "item_code": d.item_code, "marking": d.get("fdy_marking"), "qty": pending,
			"product_spec": spec, "metal_grade": d.get("fdy_metal_grade"), "pattern": d.get("fdy_pattern"),
			"production_method": d.get("fdy_production_method") or None,
			"req_heat_treatment": d.get("fdy_req_heat_treatment"), "req_qtm": d.get("fdy_req_qtm"),
			"req_load_test": d.get("fdy_req_load_test"), "req_painting": d.get("fdy_req_painting"),
			"priority": d.get("fdy_delivery_priority") or "Normal",
			"target_date": d.get("fdy_target_production_date") or d.delivery_date,
		})
		if not wo.production_method:
			wo.production_method = frappe.db.get_value("Foundry Product Specification", spec, "default_method") or "Machine"
		wo.insert()
		made.append(wo.name)
	if not made:
		frappe.msgprint(_("All casting lines are already planned (or have no product specification)."))
	return made
