# Copyright (c) 2026, EDCons Castings and contributors
"""Proof-load test (e.g. manhole covers EN 124 / IS 1726 class load)."""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, flt

from edcon_foundry.foundry_management.doctype.foundry_qtm_test_result.foundry_qtm_test_result import check_calibration
from edcon_foundry.utils.common import make_ncr
from edcon_foundry.utils.trace import recompute_batch_status


class FoundryLoadTest(Document):
	def validate(self):
		wo = frappe.db.get_value("Foundry Work Order", self.work_order, ["req_load_test", "product_spec"], as_dict=True)
		if not cint(wo.req_load_test):
			frappe.throw(_("Load test is not required for this product / customer specification"))
		if frappe.db.get_value("Batch", self.batch_no, "fdy_work_order") != self.work_order:
			frappe.throw(_("Batch does not belong to this work order"))
		check_calibration(self.test_machine, self.test_date)
		spec = frappe.db.get_value("Foundry Product Specification", wo.product_spec,
								   ["load_required_kn", "load_hold_seconds", "max_deflection_mm"], as_dict=True)
		self.required_load_kn = spec.load_required_kn
		self.required_hold_seconds = spec.load_hold_seconds
		self.max_deflection_mm = spec.max_deflection_mm
		ok = flt(self.actual_load_kn) >= flt(self.required_load_kn) and cint(self.holding_seconds) >= cint(self.required_hold_seconds)
		if flt(self.max_deflection_mm) and flt(self.deflection_mm) > flt(self.max_deflection_mm):
			ok = False
		if cint(self.cracked):
			ok = False
		self.result = "Pass" if ok else "Fail"
		if self.retest_of:
			prev = frappe.db.get_value("Foundry Load Test", self.retest_of, ["batch_no", "docstatus"], as_dict=True)
			if prev.batch_no != self.batch_no or prev.docstatus != 1:
				frappe.throw(_("Retest must refer to a submitted test of the same lot"))

	def on_submit(self):
		recompute_batch_status(self.batch_no)
		if self.result == "Fail":
			ncr = make_ncr(self, "Load Test", _("Load test failed: {0} kN applied vs {1} kN required, set {2} mm. Lot {3} BLOCKED.")
						   .format(self.actual_load_kn, self.required_load_kn, self.deflection_mm, self.batch_no),
						   heat=self.heat, work_order=self.work_order, batch_no=self.batch_no, item_code=self.item_code)
			self.db_set("ncr", ncr)

	def on_cancel(self):
		recompute_batch_status(self.batch_no)
