# Copyright (c) 2026, EDCons Castings and contributors
"""Visual inspection gate (after shakeout / after an operation / final)."""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from edcon_foundry.utils.common import make_ncr, settings
from edcon_foundry.utils.stock import cancel_entries, make_stock_entry


class FoundryVisualInspection(Document):
	def validate(self):
		from edcon_foundry.foundry_management.doctype.foundry_work_order.foundry_work_order import get_availability

		wo = frappe.db.get_value("Foundry Work Order", self.work_order, ["docstatus", "item_code"], as_dict=True)
		if wo.docstatus != 1:
			frappe.throw(_("Work order is not released"))
		if frappe.db.get_value("Batch", self.batch_no, "fdy_work_order") != self.work_order:
			frappe.throw(_("Batch {0} does not belong to {1}").format(self.batch_no, self.work_order))
		if self.stage == "After Operation" and not self.operation:
			frappe.throw(_("Select the operation that was just completed"))
		if self.stage != "After Operation":
			self.operation = None
		self.available_qty = get_availability(self.work_order, self.operation, self.stage)
		if self.stage != "Final" and flt(self.inspected_qty) > flt(self.available_qty) + 0.0001:
			frappe.throw(_("Only {0} pcs are awaiting inspection at this stage").format(self.available_qty))
		parts = flt(self.passed_qty) + flt(self.rework_qty) + flt(self.hold_qty) + flt(self.rejected_qty)
		if not parts:
			self.passed_qty = self.inspected_qty
		elif abs(parts - flt(self.inspected_qty)) > 0.0001:
			frappe.throw(_("Pass + Rework + Hold + Reject must equal Inspected ({0})").format(self.inspected_qty))
		bad = flt(self.rejected_qty) + flt(self.rework_qty) + flt(self.hold_qty)
		if bad and sum(flt(d.qty) for d in self.defects) < bad - 0.0001:
			frappe.throw(_("Record the defects (with quantity) for all failed / rework / hold pieces"))
		if flt(self.rejected_qty) or flt(self.hold_qty):
			self.result = "Fail" if not flt(self.passed_qty) else ("Hold" if flt(self.hold_qty) and not flt(self.rejected_qty) else "Partial")
		elif flt(self.rework_qty):
			self.result = "Partial"
		else:
			self.result = "Pass"

	def on_submit(self):
		s = settings()
		item = frappe.db.get_value("Foundry Work Order", self.work_order, "item_code")
		if flt(self.rejected_qty):
			se = make_stock_entry(self, "reject", "Material Transfer", [
				{"item_code": item, "qty": self.rejected_qty, "s_warehouse": s.wh_casting_wip,
				 "t_warehouse": s.wh_rejected_castings, "batch_no": self.batch_no}])
			self.db_set("reject_stock_entry", se)
		if flt(self.rejected_qty) or flt(self.hold_qty):
			defects = ", ".join(f"{d.defect} x{flt(d.qty)}" for d in self.defects)
			ncr = make_ncr(self, "Visual", _("Visual {0}: rejected {1}, hold {2}. Defects: {3}").format(
				self.stage, flt(self.rejected_qty), flt(self.hold_qty), defects),
				heat=self.heat, work_order=self.work_order, batch_no=self.batch_no, item_code=item,
				qty=flt(self.rejected_qty) + flt(self.hold_qty))
			self.db_set("ncr", ncr)
		self._refresh()

	def on_cancel(self):
		cancel_entries(self)
		self._refresh()

	def _refresh(self):
		from edcon_foundry.foundry_management.doctype.foundry_work_order.foundry_work_order import update_wo_progress

		update_wo_progress(self.work_order)
