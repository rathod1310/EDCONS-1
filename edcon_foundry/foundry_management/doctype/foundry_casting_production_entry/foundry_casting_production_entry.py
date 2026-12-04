# Copyright (c) 2026, EDCons Castings and contributors
"""Cooling, shakeout and casting separation.

Stock (one Repack entry):
  OUT: Molten metal (batch = heat) from Casting WIP, kg actually poured for this work order
  IN : Good castings  -> Casting WIP, batch <HEAT>-<WO>  (heat traceable, marking on batch)
	   Runner & riser -> Scrap Yard, batch <HEAT>-RR  (scrap rate, reuse pending approval)
	   Rejected cast. -> Scrap Yard, batch <HEAT>-REJ (scrap rate)
  Good castings take the remaining metal value  => actual metal cost per casting.
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from edcon_foundry import labour
from edcon_foundry.utils.common import ensure_batch, settings
from edcon_foundry.utils.stock import cancel_entries, make_stock_entry


class FoundryCastingProductionEntry(Document):
	def validate(self):
		pe = frappe.db.get_value("Foundry Pouring Entry", self.pouring_entry, ["heat", "docstatus"], as_dict=True)
		if not pe or pe.docstatus != 1:
			frappe.throw(_("Pouring entry must be submitted"))
		if pe.heat != self.heat:
			frappe.throw(_("Pouring entry {0} belongs to heat {1}").format(self.pouring_entry, pe.heat))
		poured = frappe.db.sql("""select sum(pour_weight), sum(moulds_poured) from `tabFoundry Pouring Detail`
			where parent=%s and work_order=%s""", (self.pouring_entry, self.work_order))[0]
		if not poured or not poured[0]:
			frappe.throw(_("Work order {0} was not poured in {1}").format(self.work_order, self.pouring_entry))
		used = frappe.db.sql("""select sum(metal_consumed_weight), sum(moulds) from `tabFoundry Casting Production Entry`
			where docstatus=1 and pouring_entry=%s and work_order=%s and name!=%s""",
							 (self.pouring_entry, self.work_order, self.name))[0]
		balance = flt(poured[0]) - flt(used[0])
		if not flt(self.metal_consumed_weight):
			self.metal_consumed_weight = balance
			self.moulds = self.moulds or max(0, int(poured[1] or 0) - int(used[1] or 0))
		if flt(self.metal_consumed_weight) > balance + 0.001:
			frappe.throw(_("Only {0} kg poured for this work order remains to be knocked out").format(flt(balance, 3)))
		if flt(self.good_qty) + flt(self.rejected_qty) != flt(self.total_castings):
			frappe.throw(_("Good + Rejected must equal Total Castings Separated"))
		if self.rejected_qty and not flt(self.rejected_scrap_weight):
			self.rejected_scrap_weight = flt(self.rejected_qty) * flt(self.casting_weight)
		accounted = flt(self.good_qty) * flt(self.casting_weight) + flt(self.runner_riser_weight) + flt(self.rejected_scrap_weight)
		self.weight_variance = flt(self.metal_consumed_weight) - accounted
		tol = flt(settings().casting_weight_tolerance_pct) / 100 * flt(self.metal_consumed_weight)
		if abs(self.weight_variance) > tol and not self.remarks:
			frappe.throw(_("Weight variance {0} kg is beyond tolerance. Check runner/riser weight or explain in Remarks.")
						 .format(flt(self.weight_variance, 2)), title=_("Unexplained weight difference"))
		if not self.moulding_operation:
			self.moulding_operation = "Machine Moulding" if self.production_method == "Machine" else "Hand Moulding"
			if not frappe.db.exists("Foundry Operation Master", self.moulding_operation):
				self.moulding_operation = None
		for w in self.workers:
			if w.accepted_qty is None:
				w.accepted_qty = w.completed_qty

	def on_submit(self):
		s = settings()
		wo = frappe.get_doc("Foundry Work Order", self.work_order)
		grade = frappe.db.get_value("Foundry Heat Register", self.heat, "metal_grade")
		molten = frappe.db.get_value("Foundry Metal Grade", grade, "molten_item")
		batch = ensure_batch(wo.item_code, f"{self.heat}-{wo.name}", fdy_heat=self.heat, fdy_work_order=wo.name,
							 fdy_sales_order=wo.sales_order, fdy_marking=wo.marking, fdy_metal_grade=grade,
							 fdy_qc_status="In Process")
		scrap_rate = flt(s.scrap_valuation_rate)
		items = [{"item_code": molten, "qty": self.metal_consumed_weight, "s_warehouse": s.wh_casting_wip,
				  "batch_no": self.heat}]
		if flt(self.good_qty):
			items.append({"item_code": wo.item_code, "qty": self.good_qty, "t_warehouse": s.wh_casting_wip,
						  "batch_no": batch, "is_finished_item": 1})
		for qty, item, suffix in ((self.runner_riser_weight, s.item_runner_riser_scrap, "RR"),
								  (self.rejected_scrap_weight, s.item_rejected_casting_scrap, "REJ")):
			if flt(qty):
				b = ensure_batch(item, f"{self.heat}-{suffix}", fdy_heat=self.heat, fdy_metal_grade=grade,
								 fdy_qc_status="Pending", fdy_reuse_approved=0)
				items.append({"item_code": item, "qty": qty, "t_warehouse": s.wh_scrap_yard, "batch_no": b})

		def set_rates(se):
			out = sum(flt(d.basic_amount) for d in se.items if d.s_warehouse and not d.t_warehouse)
			scrap_rows = [d for d in se.items if d.t_warehouse and d.item_code != wo.item_code]
			fg_rows = [d for d in se.items if d.t_warehouse and d.item_code == wo.item_code]
			scrap_kg = sum(flt(d.qty) for d in scrap_rows)
			rate = scrap_rate
			if not fg_rows:  # everything rejected: scrap carries the whole value
				rate = out / scrap_kg if scrap_kg else 0
			elif scrap_kg * rate > out:
				rate = out / scrap_kg * 0.5
			for d in scrap_rows:
				d.set_basic_rate_manually = 1
				d.basic_rate = rate
				d.allow_zero_valuation_rate = 1 if not rate else 0
			remaining = out - scrap_kg * rate
			for d in fg_rows:
				d.set_basic_rate_manually = 1
				d.basic_rate = remaining / flt(d.qty)

		se = make_stock_entry(self, "shakeout", "Repack", items, manual_rates=set_rates,
							  remarks=f"Shakeout {self.name}: heat {self.heat}, {wo.name}")
		sed = frappe.get_doc("Stock Entry", se)
		metal_cost = sum(flt(d.amount) for d in sed.items if d.s_warehouse and not d.t_warehouse)
		scrap_value = sum(flt(d.amount) for d in sed.items if d.t_warehouse and d.item_code != wo.item_code)
		self.db_set({"stock_entry": se, "batch_no": batch, "metal_cost": metal_cost, "scrap_value": scrap_value})

		from edcon_foundry.foundry_management.doctype.foundry_pattern_register.foundry_pattern_register import record_usage
		record_usage(self.pattern, self.moulds, self.work_order, self.heat, self.name)
		labour.create_entries(self, self.moulding_operation, self.work_order, wo.item_code, wo.marking, self.heat,
							  link_field="casting_entry")
		self._refresh()

	def on_cancel(self):
		labour.cancel_entries(self, link_field="casting_entry")
		cancel_entries(self)
		from edcon_foundry.foundry_management.doctype.foundry_pattern_register.foundry_pattern_register import reverse_usage
		reverse_usage(self.pattern, self.name)
		self._refresh()

	def _refresh(self):
		from edcon_foundry.foundry_management.doctype.foundry_heat_register.foundry_heat_register import refresh_heat_pouring
		from edcon_foundry.foundry_management.doctype.foundry_work_order.foundry_work_order import update_wo_progress

		refresh_heat_pouring(self.heat)
		update_wo_progress(self.work_order)
