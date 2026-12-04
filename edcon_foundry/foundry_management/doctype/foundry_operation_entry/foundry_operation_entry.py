# Copyright (c) 2026, EDCons Castings and contributors
"""Shot blasting / grinding / fettling / heat treatment / painting ... (one document type for every
route operation, so the shop floor learns one screen). Partial completion = several entries."""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from edcon_foundry import labour
from edcon_foundry.utils.common import batch_qty, make_ncr, settings
from edcon_foundry.utils.stock import cancel_entries, entry_value, make_stock_entry


class FoundryOperationEntry(Document):
	def validate(self):
		wo = frappe.get_doc("Foundry Work Order", self.work_order)
		if wo.docstatus != 1 or wo.status in ("Stopped", "Cancelled"):
			frappe.throw(_("Work order {0} is not open for production").format(self.work_order))
		route = [r.operation for r in wo.operations]
		if self.operation not in route:
			frappe.throw(_("{0} is not in the route of {1}: {2}").format(self.operation, self.work_order, " → ".join(route)))
		b = frappe.db.get_value("Batch", self.batch_no, ["fdy_work_order", "fdy_qc_status"], as_dict=True)
		if not b or b.fdy_work_order != self.work_order:
			frappe.throw(_("Batch {0} does not belong to work order {1}").format(self.batch_no, self.work_order))
		if b.fdy_qc_status == "Blocked":
			frappe.throw(_("Batch {0} is BLOCKED (failed mandatory test). Process it only after NCR disposition.")
						 .format(self.batch_no))
		if not self.workstation:
			self.workstation = next((r.workstation for r in wo.operations if r.operation == self.operation), None)
		row = next(r for r in wo.operations if r.operation == self.operation)
		self.available_qty = flt(row.available_qty)
		if flt(self.input_qty) <= 0:
			frappe.throw(_("Input quantity must be positive"))
		if not self.is_rework and flt(self.input_qty) > flt(self.available_qty) + 0.0001:
			prev = route.index(self.operation)
			hint = _("waiting for Visual QC of {0}").format(route[prev - 1]) if prev and wo.operations[prev - 1].visual_qc_after else ""
			frappe.throw(_("Only {0} pcs are available for {1} {2}. Earlier operation / mandatory QC is pending.")
						 .format(flt(self.available_qty), self.operation, hint), title=_("Blocked by previous step"))
		wip = batch_qty(self.batch_no, settings().wh_casting_wip, wo.item_code)
		if flt(self.input_qty) > wip + 0.0001:
			frappe.throw(_("Batch {0} has only {1} pcs in Casting WIP").format(self.batch_no, wip))
		if flt(self.accepted_qty) + flt(self.rejected_qty) + flt(self.rework_qty) != flt(self.input_qty):
			if not flt(self.accepted_qty) and not flt(self.rejected_qty) and not flt(self.rework_qty):
				self.accepted_qty = self.input_qty
			else:
				frappe.throw(_("Completed OK + Rejected + Rework must equal Input ({0})").format(self.input_qty))
		if flt(self.rejected_qty) and not self.reject_defect:
			frappe.throw(_("Select the defect for rejected pieces"))
		self.pending_qty = max(0, flt(self.available_qty) - flt(self.input_qty)) if not self.is_rework else 0
		if self.operation_type == "Heat Treatment" and (not flt(self.ht_temperature) or not self.ht_hold_minutes):
			frappe.throw(_("Record actual heat-treatment temperature and holding time"))
		for w in self.workers:
			if w.accepted_qty is None:
				w.accepted_qty = w.completed_qty
		if sum(flt(w.completed_qty) for w in self.workers) > flt(self.input_qty) + 0.0001:
			frappe.throw(_("Workers' completed quantity exceeds input quantity"))

	def on_submit(self):
		s = settings()
		item = frappe.db.get_value("Foundry Work Order", self.work_order, "item_code")
		if flt(self.rejected_qty):
			se = make_stock_entry(self, "reject", "Material Transfer", [
				{"item_code": item, "qty": self.rejected_qty, "s_warehouse": s.wh_casting_wip,
				 "t_warehouse": s.wh_rejected_castings, "batch_no": self.batch_no}])
			self.db_set("reject_stock_entry", se)
			make_ncr(self, "Visual", _("{0} pcs rejected at {1} ({2})").format(self.rejected_qty, self.operation,
																				 self.reject_defect),
					 heat=self.heat, work_order=self.work_order, batch_no=self.batch_no, item_code=item,
					 qty=self.rejected_qty)
		if self.consumables:
			se = make_stock_entry(self, "consumables", "Material Issue", [
				{"item_code": c.item_code, "qty": c.qty, "s_warehouse": c.warehouse, "batch_no": c.batch_no,
				 "expense_account": s.consumption_account} for c in self.consumables])
			self.db_set({"consumable_stock_entry": se, "consumable_cost": entry_value(se, outgoing=True)})
		labour.create_entries(self, self.operation, self.work_order, item, self.marking, self.heat)
		self._refresh()

	def on_cancel(self):
		labour.cancel_entries(self)
		cancel_entries(self)
		self._refresh()

	def _refresh(self):
		from edcon_foundry.foundry_management.doctype.foundry_work_order.foundry_work_order import update_wo_progress

		update_wo_progress(self.work_order)
