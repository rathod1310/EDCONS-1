# Copyright (c) 2026, EDCons Castings and contributors
"""Pouring (QC-04 pouring record). Hard gates: Heat QC approved + mould inspection approved.
Stock: molten metal batch (heat) moves Melting Shop -> Casting WIP for the kg poured."""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, flt

from edcon_foundry.utils.common import batch_qty, settings
from edcon_foundry.utils.stock import cancel_entries, make_stock_entry


class FoundryPouringEntry(Document):
	def validate(self):
		heat = frappe.db.get_value("Foundry Heat Register", self.heat,
								   ["status", "heat_qc_status", "metal_grade", "company"], as_dict=True)
		# Non-negotiable rule 2
		if heat.heat_qc_status != "Approved" or heat.status not in ("Ready for Pouring", "Pouring In Progress"):
			frappe.throw(_("POURING BLOCKED: heat {0} is '{1}' (Heat QC: {2}). Pouring is allowed only after Heat QC approval.")
						 .format(self.heat, heat.status, heat.heat_qc_status), title=_("Heat QC not approved"))
		s = settings()
		grade = frappe.get_cached_doc("Foundry Metal Grade", heat.metal_grade)
		self.available_metal = batch_qty(self.heat, s.wh_melting, grade.molten_item)
		for r in self.items:
			wo = frappe.db.get_value("Foundry Work Order", r.work_order, ["docstatus", "metal_grade", "status"], as_dict=True)
			if wo.docstatus != 1 or wo.status in ("Stopped", "Cancelled"):
				frappe.throw(_("Row {0}: work order {1} is not open").format(r.idx, r.work_order))
			if wo.metal_grade != heat.metal_grade:  # rule 4
				frappe.throw(_("Row {0}: {1} needs grade {2}; heat is {3}").format(r.idx, r.work_order, wo.metal_grade,
																					heat.metal_grade))
			if cint(s.mandatory_mould_inspection):  # rule 3
				mi = frappe.db.get_value("Foundry Mould Inspection",
										 {"heat": self.heat, "work_order": r.work_order, "docstatus": 1, "result": "Approved"},
										 "name", order_by="creation desc")
				if not mi:
					frappe.throw(_("POURING BLOCKED: no approved Mould Inspection for heat {0} / work order {1}")
								 .format(self.heat, r.work_order), title=_("Mould not approved"))
				r.mould_inspection = mi
			t = flt(r.pour_temperature)
			if t and cint(s.block_pour_temp_out_of_range):
				if (flt(grade.min_pour_temp) and t < flt(grade.min_pour_temp)) or (flt(grade.max_pour_temp) and t > flt(grade.max_pour_temp)):
					frappe.throw(_("Row {0}: pouring temperature {1}°C outside approved range {2}-{3}°C")
								 .format(r.idx, t, grade.min_pour_temp, grade.max_pour_temp))
			if flt(r.pour_weight) <= 0 or cint(r.moulds_poured) <= 0:
				frappe.throw(_("Row {0}: enter moulds poured and pour weight").format(r.idx))
		self.total_pour_weight = sum(flt(r.pour_weight) for r in self.items)
		self.total_moulds = sum(cint(r.moulds_poured) for r in self.items)
		if self.total_pour_weight > flt(self.available_metal) + 0.001:
			frappe.throw(_("Poured {0} kg is more than molten metal available in furnace ({1} kg)")
						 .format(self.total_pour_weight, flt(self.available_metal, 3)))

	@frappe.whitelist()
	def fetch_allocations(self):
		heat = frappe.get_doc("Foundry Heat Register", self.heat)
		self.set("items", [])
		for a in heat.allocations:
			remaining_w = max(0, flt(a.allocated_weight) - flt(a.actual_pouring_weight))
			remaining_m = max(0, cint(a.moulds_planned) - cint(a.moulds_poured))
			self.append("items", {"work_order": a.work_order, "pattern": a.pattern,
								  "moulds_poured": remaining_m, "pour_weight": remaining_w})
		return self

	def on_submit(self):
		s = settings()
		molten = frappe.db.get_value("Foundry Metal Grade", self.metal_grade, "molten_item")
		se = make_stock_entry(self, "pour", "Material Transfer", [
			{"item_code": molten, "qty": self.total_pour_weight, "s_warehouse": s.wh_melting,
			 "t_warehouse": s.wh_casting_wip, "batch_no": self.heat}])
		self.db_set("stock_entry", se)
		self._refresh()

	def before_cancel(self):
		if frappe.db.exists("Foundry Casting Production Entry", {"pouring_entry": self.name, "docstatus": 1}):
			frappe.throw(_("Cancel the Casting Production Entries made from this pouring first"))

	def on_cancel(self):
		cancel_entries(self)
		self._refresh()

	def _refresh(self):
		from edcon_foundry.foundry_management.doctype.foundry_heat_register.foundry_heat_register import refresh_heat_pouring
		from edcon_foundry.foundry_management.doctype.foundry_work_order.foundry_work_order import update_wo_progress

		refresh_heat_pouring(self.heat)
		for wo in {r.work_order for r in self.items}:
			update_wo_progress(wo)
