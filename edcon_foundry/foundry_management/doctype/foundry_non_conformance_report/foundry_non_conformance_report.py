# Copyright (c) 2026, EDCons Castings and contributors
"""NCR: submitting = approving the disposition (Final QC Manager)."""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from edcon_foundry.utils.common import batch_qty, record_override, settings
from edcon_foundry.utils.stock import cancel_entries, make_stock_entry
from edcon_foundry.utils.trace import recompute_batch_status


class FoundryNonConformanceReport(Document):
	def before_submit(self):
		frappe.only_for(("Final QC Manager", "Foundry Administrator", "Management Owner"))
		self.approved_by = frappe.session.user
		self.status = "Disposition Approved"
		if self.disposition == "Use As Is (Concession)":
			record_override(self, "Release non-conforming material by concession", self.disposition_remarks)

	def on_submit(self):
		s = settings()
		is_casting = self.item_code and frappe.db.get_value("Item", self.item_code, "fdy_is_casting")
		if self.disposition == "Scrap" and self.batch_no and is_casting and flt(self.qty):
			src = s.wh_rejected_castings
			if batch_qty(self.batch_no, src, self.item_code) < flt(self.qty):
				src = s.wh_casting_wip
			cw = flt(frappe.db.get_value("Foundry Work Order", self.work_order, "casting_weight")) or 1
			heat = self.heat or frappe.db.get_value("Batch", self.batch_no, "fdy_heat")
			grade = frappe.db.get_value("Batch", self.batch_no, "fdy_metal_grade")
			from edcon_foundry.utils.common import ensure_batch
			sb = ensure_batch(s.item_rejected_casting_scrap, f"{heat}-REJ", fdy_heat=heat, fdy_metal_grade=grade,
							  fdy_reuse_approved=0, fdy_qc_status="Pending")
			rate = flt(s.scrap_valuation_rate)
			se = make_stock_entry(self, "scrap", "Repack", [
				{"item_code": self.item_code, "qty": self.qty, "s_warehouse": src, "batch_no": self.batch_no},
				{"item_code": s.item_rejected_casting_scrap, "qty": flt(self.qty) * cw, "t_warehouse": s.wh_scrap_yard,
				 "batch_no": sb, "set_basic_rate_manually": 1, "basic_rate": rate,
				 "expense_account": s.rejection_loss_account, "allow_zero_valuation_rate": 0 if rate else 1}])
			self.db_set("stock_entry", se)
		elif self.disposition == "Rework" and self.batch_no and is_casting and flt(self.qty):
			if batch_qty(self.batch_no, s.wh_rejected_castings, self.item_code) >= flt(self.qty):
				se = make_stock_entry(self, "rework", "Material Transfer", [
					{"item_code": self.item_code, "qty": self.qty, "s_warehouse": s.wh_rejected_castings,
					 "t_warehouse": s.wh_casting_wip, "batch_no": self.batch_no}])
				self.db_set("stock_entry", se)
			frappe.msgprint(_("Rework: record the repair with an Operation Entry marked 'Rework Pass'."), alert=True)
		elif self.disposition == "Use As Is (Concession)" and self.batch_no:
			frappe.db.set_value("Batch", self.batch_no, "fdy_concession_ncr", self.name, update_modified=False)
			recompute_batch_status(self.batch_no)
		elif self.disposition == "Return to Supplier":
			frappe.msgprint(_("Create the Purchase Return from the Purchase Receipt for the rejected quantity "
							  "(stock is in the RM Rejected warehouse)."), alert=True)
		self.db_set("status", "Closed" if self.disposition != "Retest" else "Disposition Approved")

	def on_cancel(self):
		cancel_entries(self)
		if self.disposition == "Use As Is (Concession)" and self.batch_no:
			frappe.db.set_value("Batch", self.batch_no, "fdy_concession_ncr", None, update_modified=False)
			recompute_batch_status(self.batch_no)
		self.db_set("status", "Open")
