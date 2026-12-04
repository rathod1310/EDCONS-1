# Copyright (c) 2026, EDCons Castings and contributors
import frappe
from frappe.model.document import Document
from frappe.utils import flt, getdate, nowdate


class FoundryPatternRegister(Document):
	def validate(self):
		self.maintenance_cost = sum(flt(r.cost) for r in self.maintenance)
		last = sorted(self.maintenance, key=lambda r: getdate(r.date))[-1] if self.maintenance else None
		if last and last.condition_after:
			self.condition = last.condition_after
		if self.condition == "Damaged" and self.status == "Active":
			self.status = "Blocked"
			frappe.msgprint(f"Pattern {self.name} blocked because its condition is Damaged.", alert=True)


def record_usage(pattern, moulds, work_order=None, heat=None, reference=None):
	"""Called on Casting Production Entry submit."""
	if not pattern:
		return
	doc = frappe.get_doc("Foundry Pattern Register", pattern)
	doc.append("usage", {"date": nowdate(), "work_order": work_order, "heat": heat,
						 "moulds": moulds, "reference": reference})
	doc.usage_count = (doc.usage_count or 0) + int(moulds or 0)
	doc.last_used_date = nowdate()
	doc.flags.ignore_permissions = True
	doc.save()


def reverse_usage(pattern, reference):
	if not pattern:
		return
	doc = frappe.get_doc("Foundry Pattern Register", pattern)
	for row in list(doc.usage):
		if row.reference == reference:
			doc.usage_count = max(0, (doc.usage_count or 0) - int(row.moulds or 0))
			doc.remove(row)
	doc.flags.ignore_permissions = True
	doc.save()
