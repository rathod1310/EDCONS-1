# Copyright (c) 2026, EDCons Castings and contributors
"""QC-03 Pre-pouring mould inspection."""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint

from edcon_foundry.utils.common import check_pattern, settings


class FoundryMouldInspection(Document):
	def validate(self):
		wo = frappe.db.get_value("Foundry Work Order", self.work_order, ["metal_grade", "docstatus", "pattern"], as_dict=True)
		grade = frappe.db.get_value("Foundry Heat Register", self.heat, "metal_grade")
		if wo.docstatus != 1:
			frappe.throw(_("Work order is not released"))
		if wo.metal_grade != grade:
			frappe.throw(_("Work order grade {0} does not match heat grade {1}").format(wo.metal_grade, grade))
		if not self.checklist:
			for c in settings().mould_checklist:
				self.append("checklist", {"check_point": c.check_point, "mandatory": c.mandatory})
		g = frappe.db.get_value("Foundry Metal Grade", grade, ["min_pour_temp", "max_pour_temp"], as_dict=True)
		if g and (g.min_pour_temp or g.max_pour_temp):
			self.approved_temp_range = f"{g.min_pour_temp or '-'} to {g.max_pour_temp or '-'} °C"

	def before_submit(self):
		if self.result == "Approved":
			check_pattern(self.pattern)
			bad = [c.check_point for c in self.checklist if cint(c.mandatory) and c.result != "OK"]
			if bad:
				frappe.throw(_("Cannot approve - mandatory checks not OK: {0}").format(", ".join(bad)))
