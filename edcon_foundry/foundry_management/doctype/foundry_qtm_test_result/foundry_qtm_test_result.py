# Copyright (c) 2026, EDCons Castings and contributors
"""QTM / mechanical test of a heat's test bar. Failed results are never overwritten:
a retest is a new document with 'Retest Of' pointing to the failed one."""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate

from edcon_foundry.utils.common import evaluate_readings, make_ncr
from edcon_foundry.utils.trace import refresh_heat_mech_status


def check_calibration(equipment, on_date):
	due, status = frappe.db.get_value("Foundry Test Equipment", equipment, ["calibration_due_date", "status"])
	if status != "Active":
		frappe.throw(_("Equipment {0} is out of service").format(equipment))
	if due and getdate(due) < getdate(on_date):
		frappe.throw(_("Calibration of {0} expired on {1}. Results from an uncalibrated machine are not accepted.")
					 .format(equipment, due), title=_("Calibration expired"))


class FoundryQTMTestResult(Document):
	def validate(self):
		check_calibration(self.test_machine, self.test_date)
		if not self.readings:
			self.load_requirements()
		self.result = {"Within Spec": "Pass", "Out of Spec": "Fail"}.get(evaluate_readings(self.readings), "")
		if self.retest_of:
			prev = frappe.db.get_value("Foundry QTM Test Result", self.retest_of, ["heat", "result", "docstatus"], as_dict=True)
			if prev.heat != self.heat or prev.docstatus != 1:
				frappe.throw(_("Retest must refer to a submitted test of the same heat"))

	@frappe.whitelist()
	def load_requirements(self):
		grade = self.metal_grade or frappe.db.get_value("Foundry Test Bar Register", self.test_bar, "metal_grade")
		g = frappe.get_cached_doc("Foundry Metal Grade", grade)
		self.set("readings", [])
		for p in g.mechanical:
			self.append("readings", {"parameter": p.parameter, "unit": p.unit, "min_value": p.min_value,
									 "max_value": p.max_value, "mandatory": p.mandatory})

	def before_submit(self):
		if not self.result:
			frappe.throw(_("Enter all mandatory readings before submitting"))
		if self.retest_of and not any(r in frappe.get_roles() for r in ("Final QC Manager", "Foundry Administrator",
																		 "QTM Testing Operator")):
			frappe.throw(_("Not authorised to record a retest"))

	def on_submit(self):
		frappe.db.set_value("Foundry Test Bar Register", self.test_bar,
							{"test_status": "Passed" if self.result == "Pass" else "Failed", "latest_test": self.name})
		status = refresh_heat_mech_status(self.heat)
		if self.result == "Fail":
			ncr = make_ncr(self, "Mechanical Test",
						   _("QTM failed on test bar {0} of heat {1}. All castings of this heat are BLOCKED.")
						   .format(self.test_bar, self.heat), heat=self.heat)
			self.db_set("ncr", ncr)
			frappe.msgprint(_("Heat {0} mechanical status: {1}. Affected lots are blocked - see 'Heat Traceability' report.")
							.format(self.heat, status), indicator="red")

	def on_cancel(self):
		last = frappe.db.get_value("Foundry QTM Test Result", {"test_bar": self.test_bar, "docstatus": 1},
								   ["name", "result"], order_by="creation desc", as_dict=True)
		frappe.db.set_value("Foundry Test Bar Register", self.test_bar, {
			"test_status": ("Passed" if last.result == "Pass" else "Failed") if last else "Pending",
			"latest_test": last.name if last else None})
		refresh_heat_mech_status(self.heat)
