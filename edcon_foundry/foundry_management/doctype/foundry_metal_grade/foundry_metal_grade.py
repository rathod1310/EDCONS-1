# Copyright (c) 2026, EDCons Castings and contributors
import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt


class FoundryMetalGrade(Document):
	def validate(self):
		for r in self.chemistry:
			if flt(r.max_pct) and flt(r.min_pct) > flt(r.max_pct):
				frappe.throw(_("Row {0}: Min % is greater than Max % for {1}").format(r.idx, r.element))
		for r in self.mechanical:
			if flt(r.max_value) and flt(r.min_value) > flt(r.max_value):
				frappe.throw(_("Row {0}: Min is greater than Max for {1}").format(r.idx, r.parameter))
		if flt(self.max_pour_temp) and flt(self.min_pour_temp) > flt(self.max_pour_temp):
			frappe.throw(_("Min pouring temperature is greater than max"))
		seen = set()
		for r in self.compatible_grades:
			if r.metal_grade in seen:
				frappe.throw(_("Duplicate compatible grade {0}").format(r.metal_grade))
			seen.add(r.metal_grade)

	def on_update(self):
		self.ensure_molten_item()

	def ensure_molten_item(self):
		"""Each grade gets one batch-tracked 'Molten Metal' item (kg). Batch = Heat No."""
		code = f"MOLTEN-{frappe.scrub(self.name).upper().replace('_', '-')}"[:140]
		if not frappe.db.exists("Item", code):
			group = frappe.db.get_single_value("Foundry Settings", "molten_item_group") or "Molten Metal"
			if not frappe.db.exists("Item Group", group):
				frappe.get_doc({"doctype": "Item Group", "item_group_name": group,
								"parent_item_group": "All Item Groups"}).insert(ignore_permissions=True)
			frappe.get_doc({
				"doctype": "Item", "item_code": code, "item_name": f"Molten Metal - {self.name}",
				"item_group": group, "stock_uom": "Kg" if frappe.db.exists("UOM", "Kg") else "Nos",
				"is_stock_item": 1, "has_batch_no": 1, "fdy_metal_grade": self.name,
				"description": "System item: liquid metal produced by a heat. Do not purchase or sell.",
				"is_purchase_item": 0, "is_sales_item": 0,
			}).insert(ignore_permissions=True)
		if self.molten_item != code:
			self.db_set("molten_item", code, update_modified=False)
		return code

	def allowed_scrap_grades(self):
		return {self.name} | {r.metal_grade for r in self.compatible_grades}
