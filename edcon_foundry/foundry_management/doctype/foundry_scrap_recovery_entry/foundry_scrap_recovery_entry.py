# Copyright (c) 2026, EDCons Castings and contributors
"""Scrap register: record scrap with its source heat/grade, and approve (or reject) scrap batches for
furnace reuse. Only approved, grade-compatible scrap can be charged into a heat."""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from edcon_foundry.utils.common import batch_qty, ensure_batch, settings
from edcon_foundry.utils.stock import cancel_entries, make_stock_entry

CATEGORY_ITEM = {
	"Runner and Riser Scrap": "item_runner_riser_scrap",
	"Rejected Casting Scrap": "item_rejected_casting_scrap",
	"Furnace Scrap": "item_furnace_residual",
	"Iron Particles": "item_iron_particles",
	"Internal Reusable Casting Scrap": "item_rejected_casting_scrap",
}


class FoundryScrapRecoveryEntry(Document):
	def validate(self):
		s = settings()
		if not self.item_code and CATEGORY_ITEM.get(self.scrap_category):
			self.item_code = s.get(CATEGORY_ITEM[self.scrap_category])
		if self.action != "Record New Scrap":
			if not self.batch_no:
				frappe.throw(_("Select the scrap batch"))
			b = frappe.db.get_value("Batch", self.batch_no, ["item", "fdy_metal_grade", "fdy_heat"], as_dict=True)
			self.item_code, self.metal_grade = b.item, b.fdy_metal_grade or self.metal_grade
			self.heat = self.heat or b.fdy_heat
			avail = batch_qty(self.batch_no, s.wh_scrap_yard, self.item_code)
			if not flt(self.weight_kg):
				self.weight_kg = avail
			if flt(self.weight_kg) > avail + 0.001:
				frappe.throw(_("Only {0} kg of batch {1} is in the Scrap Yard").format(avail, self.batch_no))
		if self.heat and not self.metal_grade:
			self.metal_grade = frappe.db.get_value("Foundry Heat Register", self.heat, "metal_grade")

	def on_submit(self):
		s = settings()
		if self.action == "Record New Scrap":
			if not frappe.db.get_value("Item", self.item_code, "has_batch_no"):
				frappe.throw(_("Scrap item must be batch-tracked"))
			b = ensure_batch(self.item_code, f"{self.name}", fdy_heat=self.heat, fdy_metal_grade=self.metal_grade,
							 fdy_reuse_approved=0, fdy_qc_status="Pending")
			rate = flt(s.scrap_valuation_rate)
			se = make_stock_entry(self, "receipt", "Material Receipt", [
				{"item_code": self.item_code, "qty": self.weight_kg, "t_warehouse": s.wh_scrap_yard, "batch_no": b,
				 "set_basic_rate_manually": 1, "basic_rate": rate, "allow_zero_valuation_rate": 0 if rate else 1}])
			self.db_set({"stock_entry": se, "new_batch": b})
		elif self.action == "Approve Scrap for Reuse":
			if not self.metal_grade:
				frappe.throw(_("Metal grade of the scrap must be known before it can be reused"))
			frappe.db.set_value("Batch", self.batch_no, {"fdy_reuse_approved": 1, "fdy_qc_status": "Approved",
														 "fdy_metal_grade": self.metal_grade}, update_modified=False)
			se = make_stock_entry(self, "approve", "Material Transfer", [
				{"item_code": self.item_code, "qty": self.weight_kg, "s_warehouse": s.wh_scrap_yard,
				 "t_warehouse": s.wh_rm_store, "batch_no": self.batch_no}])
			self.db_set("stock_entry", se)
		else:
			frappe.db.set_value("Batch", self.batch_no, {"fdy_reuse_approved": 0, "fdy_qc_status": "Rejected"},
								update_modified=False)

	def on_cancel(self):
		cancel_entries(self)
		if self.action != "Record New Scrap" and self.batch_no:
			frappe.db.set_value("Batch", self.batch_no, {"fdy_reuse_approved": 0, "fdy_qc_status": "Pending"},
								update_modified=False)
