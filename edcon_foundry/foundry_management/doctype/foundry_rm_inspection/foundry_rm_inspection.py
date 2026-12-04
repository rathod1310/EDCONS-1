# Copyright (c) 2026, EDCons Castings and contributors
"""QC-01 Raw material inward inspection. Created automatically when a Purchase Receipt is submitted.
Approve / reject / partially approve; stock moves QC Hold -> RM Store / RM Rejected."""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, flt

from edcon_foundry.utils.common import evaluate_readings, make_ncr, record_override, set_batch_status, settings
from edcon_foundry.utils.stock import cancel_entries, make_stock_entry


class FoundryRMInspection(Document):
	def validate(self):
		if not self.readings and self.template:
			self.load_template()
		self.auto_result = evaluate_readings(self.readings)
		if flt(self.approved_qty) + flt(self.rejected_qty) > flt(self.received_qty) + 0.0001:
			frappe.throw(_("Approved + Rejected cannot exceed received quantity"))

	@frappe.whitelist()
	def load_template(self):
		t = frappe.get_cached_doc("Foundry QC Template", self.template)
		self.set("readings", [])
		for p in t.parameters:
			self.append("readings", {"parameter": p.parameter, "unit": p.unit, "min_value": p.min_value,
									 "max_value": p.max_value, "mandatory": p.mandatory})

	def before_submit(self):
		if abs(flt(self.approved_qty) + flt(self.rejected_qty) - flt(self.received_qty)) > 0.0001:
			frappe.throw(_("Approved + Rejected must equal the received quantity ({0}). Keep the document in draft while on hold.")
						 .format(self.received_qty))
		t = frappe.get_cached_doc("Foundry QC Template", self.template) if self.template else frappe._dict()
		if flt(self.approved_qty):
			if cint(t.get("require_certificate")) and not (self.certificate_reference or self.certificate):
				frappe.throw(_("Supplier certificate is mandatory for this material"))
			result = evaluate_readings(self.readings)
			if result == "Incomplete":
				frappe.throw(_("Enter all mandatory readings before approving"))
			if result == "Out of Spec" or self.contamination == "Major" or self.visual_inspection == "Not OK":
				record_override(self, "Approve raw material with failed checks", self.remarks)
		self.status = ("Approved" if not flt(self.rejected_qty) else
					   "Rejected" if not flt(self.approved_qty) else "Partially Approved")
		self.inspector = self.inspector or frappe.session.user

	def on_submit(self):
		s = settings()
		items = []
		if flt(self.approved_qty):
			items.append({"item_code": self.item_code, "qty": self.approved_qty, "s_warehouse": self.hold_warehouse,
						  "t_warehouse": s.wh_rm_store, "batch_no": self.batch_no})
		if flt(self.rejected_qty):
			items.append({"item_code": self.item_code, "qty": self.rejected_qty, "s_warehouse": self.hold_warehouse,
						  "t_warehouse": s.wh_rm_rejected, "batch_no": self.batch_no})
		se = make_stock_entry(self, "release", "Material Transfer", items, company=self.company,
							  posting_date=self.inspection_date)
		self.db_set("stock_entry", se)
		if self.batch_no:
			set_batch_status(self.batch_no, "Rejected" if self.status == "Rejected" else "Approved")
			frappe.db.set_value("Batch", self.batch_no, "fdy_rm_inspection", self.name, update_modified=False)
		if flt(self.rejected_qty):
			make_ncr(self, "Raw Material", _("{0} {1} of {2} rejected at inward QC (supplier {3})").format(
				self.rejected_qty, self.uom or "", self.item_code, self.supplier),
				batch_no=self.batch_no, item_code=self.item_code, qty=self.rejected_qty)

	def on_cancel(self):
		cancel_entries(self)
		if self.batch_no:
			set_batch_status(self.batch_no, "Pending")
		self.db_set("status", "QC Pending")
