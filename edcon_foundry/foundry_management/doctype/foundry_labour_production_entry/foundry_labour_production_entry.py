# Copyright (c) 2026, EDCons Castings and contributors
import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from edcon_foundry.labour import get_rate
from edcon_foundry.utils.common import settings


class FoundryLabourProductionEntry(Document):
	def validate(self):
		if self.worker_type == "Employee" and not self.employee:
			frappe.throw(_("Select the Employee"))
		if self.worker_type == "Contractor" and not self.contractor:
			frappe.throw(_("Select the Contractor"))
		if not self.worker_name:
			self.worker_name = (frappe.db.get_value("Employee", self.employee, "employee_name")
								if self.employee else self.contractor)
		if self.accepted_qty is None:
			self.accepted_qty = self.completed_qty
		if flt(self.accepted_qty) + flt(self.rejected_qty) > flt(self.completed_qty) + 0.0001:
			frappe.throw(_("Accepted + Rejected cannot exceed Completed"))
		if self.work_order and not self.item_code:
			self.item_code, self.marking = frappe.db.get_value("Foundry Work Order", self.work_order,
															   ["item_code", "marking"])
		self.payment_basis = settings().labour_payment_basis or "Accepted Qty"
		self.payable_qty = flt(self.accepted_qty) if self.payment_basis == "Accepted Qty" else flt(self.completed_qty)
		if not flt(self.rate_per_pc):
			self.rate_per_pc = get_rate(self.operation, self.item_code, self.marking, self.employee,
										self.contractor, self.posting_date)
		self.labour_amount = flt(self.payable_qty) * flt(self.rate_per_pc)
		self.validate_duplicate()

	def validate_duplicate(self):
		if self.source_row:
			dup = frappe.db.get_value("Foundry Labour Production Entry",
									  {"source_row": self.source_row, "docstatus": ["<", 2], "name": ["!=", self.name]})
			if dup:
				frappe.throw(_("Labour for this production row is already recorded in {0}").format(dup))

	def before_submit(self):
		if not flt(self.rate_per_pc):
			frappe.throw(_("No approved piece rate found for {0}. Add it in Foundry Labour Rate Master.")
						 .format(self.operation))
		self.payment_status = "Unpaid"

	def before_cancel(self):
		if self.payment_status == "Paid":
			frappe.throw(_("Already paid via {0}. Cancel the payment first.").format(self.labour_payment))

	def on_submit(self):
		self._update_wo()

	def on_cancel(self):
		self._update_wo()

	def _update_wo(self):
		if self.work_order:
			from edcon_foundry.foundry_management.doctype.foundry_work_order.foundry_work_order import update_wo_progress
			update_wo_progress(self.work_order)
