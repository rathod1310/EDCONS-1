# Copyright (c) 2026, EDCons Castings and contributors
"""Sand reclamation: used sand -> reusable sand (+ iron particles + metal pieces). Unapproved reclaimed
sand stays in 'Reclaimed Sand Hold' and cannot be issued (blocked by the Stock Entry hook)."""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from edcon_foundry.utils.common import ensure_batch, settings
from edcon_foundry.utils.stock import make_stock_entry, cancel_entries


class FoundrySandRecoveryEntry(Document):
	def validate(self):
		self.reusable_sand_weight = max(0, flt(self.recovered_sand_weight) - flt(self.rejected_sand_weight))
		used = flt(self.used_sand_weight)
		self.recovery_yield_pct = self.reusable_sand_weight / used * 100 if used else 0
		self.unaccounted_weight = used - (flt(self.recovered_sand_weight) + flt(self.iron_particles_weight)
										  + flt(self.metal_scrap_weight) + flt(self.dust_waste_weight))
		if self.unaccounted_weight < -0.01:
			frappe.throw(_("Outputs ({0} kg) exceed the used sand processed").format(used - self.unaccounted_weight))
		if (flt(self.iron_particles_weight) or flt(self.metal_scrap_weight)) and not self.magnetic_separation_done:
			frappe.msgprint(_("Iron recorded but magnetic separation not ticked"), alert=True)

	def on_submit(self):
		s = settings()
		grade = frappe.db.get_value("Foundry Heat Register", self.heat, "metal_grade") if self.heat else None
		target = s.wh_sand_store if self.sand_test_result == "Approved" else s.wh_reclaimed_sand
		items = [{"item_code": s.item_used_sand, "qty": self.used_sand_weight, "s_warehouse": s.wh_sand_store}]
		if flt(self.reusable_sand_weight):
			items.append({"item_code": s.item_reclaimed_sand, "qty": self.reusable_sand_weight, "t_warehouse": target})
		for qty, item, suffix in ((self.iron_particles_weight, s.item_iron_particles, "FE"),
								  (self.metal_scrap_weight, s.item_runner_riser_scrap, "MS")):
			if flt(qty):
				b = ensure_batch(item, f"{self.name}-{suffix}", fdy_heat=self.heat, fdy_metal_grade=grade,
								 fdy_reuse_approved=0, fdy_qc_status="Pending")
				items.append({"item_code": item, "qty": qty, "t_warehouse": s.wh_scrap_yard, "batch_no": b})
		rate = flt(s.scrap_valuation_rate)

		def set_rates(se):
			out = sum(flt(d.basic_amount) for d in se.items if d.s_warehouse and not d.t_warehouse)
			metal = [d for d in se.items if d.t_warehouse and d.item_code != s.item_reclaimed_sand]
			for d in metal:
				d.set_basic_rate_manually, d.basic_rate = 1, rate
			sand = [d for d in se.items if d.item_code == s.item_reclaimed_sand]
			rest = max(0, out - sum(flt(d.qty) * rate for d in metal))
			for d in sand:
				d.set_basic_rate_manually = 1
				d.basic_rate = rest / flt(d.qty) if flt(d.qty) else 0
				d.allow_zero_valuation_rate = 1 if not d.basic_rate else 0

		self.db_set("stock_entry", make_stock_entry(self, "recovery", "Repack", items, manual_rates=set_rates))

	@frappe.whitelist()
	def approve_sand(self, result="Approved"):
		frappe.only_for(("Production Supervisor", "Foundry Administrator", "Final QC Manager"))
		if self.docstatus != 1 or self.sand_test_result != "Pending":
			frappe.throw(_("Only submitted entries with Pending sand test can be decided"))
		s = settings()
		if result == "Approved" and flt(self.reusable_sand_weight):
			make_stock_entry(self, "approve", "Material Transfer", [
				{"item_code": s.item_reclaimed_sand, "qty": self.reusable_sand_weight,
				 "s_warehouse": s.wh_reclaimed_sand, "t_warehouse": s.wh_sand_store}])
		self.db_set("sand_test_result", result)

	def on_cancel(self):
		cancel_entries(self)
