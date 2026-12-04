# Copyright (c) 2026, EDCons Castings and contributors
"""QC-02 Pre-pouring Heat QC (chemistry + temperature). Every attempt is a separate, permanent record."""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, flt

from edcon_foundry.utils.common import evaluate_readings, record_override, settings, weight_kg
from edcon_foundry.utils.stock import cancel_entries, make_stock_entry, require_stock


class FoundryHeatQC(Document):
	def validate(self):
		heat = frappe.db.get_value("Foundry Heat Register", self.heat, ["status", "metal_grade"], as_dict=True)
		if heat.status not in ("Heat QC Pending", "Heat QC Rejected") and self.docstatus == 0:
			frappe.throw(_("Heat {0} is '{1}'. Heat QC is taken after Melting Completed.").format(self.heat, heat.status))
		if self.is_new() or not self.attempt_no:
			self.attempt_no = cint(frappe.db.count("Foundry Heat QC", {"heat": self.heat, "docstatus": 1})) + 1
		if not self.readings:
			self.load_limits()
		if self.corrective_additions and self.attempt_no == 1:
			frappe.throw(_("Corrective additions are recorded on a re-test after a rejection"))
		for c in self.corrective_additions:
			c.weight_kg = weight_kg(c.item_code, c.qty)
		self.auto_result = evaluate_readings(self.readings)
		g = frappe.get_cached_doc("Foundry Metal Grade", self.metal_grade or heat.metal_grade)
		t = flt(self.metal_temperature)
		if t and ((flt(g.min_pour_temp) and t < flt(g.min_pour_temp)) or (flt(g.max_pour_temp) and t > flt(g.max_pour_temp))):
			self.auto_result = "Out of Spec"
		if self.slag_condition == "Excess Slag" and self.auto_result == "Within Spec":
			self.auto_result = "Out of Spec"

	@frappe.whitelist()
	def load_limits(self):
		"""Checklist comes from the approved grade specification - never generic hard-coded values."""
		g = frappe.get_cached_doc("Foundry Metal Grade", self.metal_grade or
								  frappe.db.get_value("Foundry Heat Register", self.heat, "metal_grade"))
		self.set("readings", [])
		for e in g.chemistry:
			self.append("readings", {"parameter": e.element, "unit": "%", "min_value": e.min_pct,
									 "max_value": e.max_pct, "mandatory": e.mandatory})
		if not g.chemistry:
			frappe.msgprint(_("Metal grade {0} has no chemistry limits defined").format(g.name), indicator="orange")

	def before_submit(self):
		if self.auto_result == "Incomplete" and self.qc_decision == "Approved":
			frappe.throw(_("All mandatory readings must be entered before approval"))
		if self.qc_decision == "Approved" and self.auto_result == "Out of Spec":
			record_override(self, "Approve heat chemistry/temperature out of specification", self.override_reason)
		self.inspector = self.inspector or frappe.session.user

	def on_submit(self):
		if self.corrective_additions:
			self.post_corrections()
		heat = frappe.get_doc("Foundry Heat Register", self.heat)
		heat.heat_qc_status = self.qc_decision
		heat.latest_heat_qc = self.name
		heat.qc_attempts = self.attempt_no
		heat.status = "Ready for Pouring" if self.qc_decision == "Approved" else "Heat QC Rejected"
		if self.qc_decision == "Approved":
			frappe.db.set_value("Batch", self.heat, "fdy_qc_status", "Approved", update_modified=False)
		heat.flags.ignore_permissions = True
		heat.save()
		if self.qc_decision == "Rejected":
			frappe.msgprint(_("Pouring is BLOCKED for heat {0}. Record corrective additions and re-test, "
							  "or close the heat (metal goes to pigs).").format(self.heat), indicator="red")

	def post_corrections(self):
		"""Alloy additions after a failed test: consumed from stock, added to the molten batch."""
		s = settings()
		molten_item = frappe.db.get_value("Foundry Metal Grade", self.metal_grade, "molten_item")
		items = []
		for c in self.corrective_additions:
			require_stock(c.item_code, c.warehouse, c.qty, c.batch_no, _("Correction row {0}").format(c.idx))
			items.append({"item_code": c.item_code, "qty": c.qty, "s_warehouse": c.warehouse, "batch_no": c.batch_no})
		add_kg = sum(flt(c.weight_kg) for c in self.corrective_additions)
		items.append({"item_code": molten_item, "qty": add_kg, "t_warehouse": s.wh_melting, "batch_no": self.heat,
					  "is_finished_item": 1})
		se = make_stock_entry(self, "correction", "Repack", items, company=frappe.db.get_value(
			"Foundry Heat Register", self.heat, "company"))
		self.db_set("correction_stock_entry", se)
		heat = frappe.get_doc("Foundry Heat Register", self.heat)
		heat.correction_weight = flt(heat.correction_weight) + add_kg
		for c in self.corrective_additions:
			heat.add_comment("Info", f"Correction {self.name}: {c.item_code} {c.qty} ({c.purpose or ''})")
		heat.update_cost()
		heat.flags.ignore_permissions = True
		heat.save()

	def before_cancel(self):
		later = frappe.db.exists("Foundry Heat QC", {"heat": self.heat, "docstatus": 1, "attempt_no": [">", self.attempt_no]})
		if later:
			frappe.throw(_("A later QC attempt exists; results are preserved in sequence"))
		if frappe.db.exists("Foundry Pouring Entry", {"heat": self.heat, "docstatus": 1}):
			frappe.throw(_("Pouring already done against this approval"))

	def on_cancel(self):
		if self.corrective_additions:
			cancel_entries(self)
			heat = frappe.get_doc("Foundry Heat Register", self.heat)
			heat.correction_weight = max(0, flt(heat.correction_weight) - sum(flt(c.weight_kg) for c in self.corrective_additions))
			heat.update_cost()
			heat.flags.ignore_permissions = True
			heat.save()
		prev = frappe.db.get_value("Foundry Heat QC", {"heat": self.heat, "docstatus": 1}, ["name", "qc_decision"],
								   order_by="attempt_no desc", as_dict=True)
		heat = frappe.get_doc("Foundry Heat Register", self.heat)
		heat.latest_heat_qc = prev.name if prev else None
		heat.heat_qc_status = prev.qc_decision if prev else "Pending"
		heat.status = {"Approved": "Ready for Pouring", "Rejected": "Heat QC Rejected"}.get(
			heat.heat_qc_status, "Heat QC Pending")
		heat.flags.ignore_permissions = True
		heat.save()
