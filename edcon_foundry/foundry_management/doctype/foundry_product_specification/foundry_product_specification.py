# Copyright (c) 2026, EDCons Castings and contributors
import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, flt


class FoundryProductSpecification(Document):
	def validate(self):
		if flt(self.pour_weight) < flt(self.casting_weight):
			frappe.throw(_("Pour weight (casting + runner/riser) cannot be less than the casting weight"))
		dup = frappe.db.exists(
			"Foundry Product Specification",
			{"item_code": self.item_code, "customer": self.customer or ["is", "not set"],
			 "marking": self.marking or ["is", "not set"], "enabled": 1, "name": ["!=", self.name]},
		)
		if dup and self.enabled:
			frappe.throw(_("An enabled specification {0} already exists for this item / customer / marking").format(dup))
		for i, r in enumerate(self.route, 1):
			r.idx = i
		if self.req_load_test and not flt(self.load_required_kn):
			frappe.throw(_("Set the Test Load (kN) for load testing"))
		self.ensure_item_is_traceable()

	def ensure_item_is_traceable(self):
		item = frappe.get_doc("Item", self.item_code)
		changed = False
		if not cint(item.has_batch_no):
			has_sle = frappe.db.exists("Stock Ledger Entry", {"item_code": item.name, "is_cancelled": 0})
			if has_sle:
				frappe.msgprint(_("Item {0} has stock transactions without batches. Heat-wise batch tracking "
								  "cannot be switched on automatically - please review.").format(item.name),
								indicator="orange")
			else:
				item.has_batch_no = 1
				changed = True
		if not cint(item.get("fdy_is_casting")):
			item.fdy_is_casting = 1
			changed = True
		if changed:
			item.flags.ignore_permissions = True
			item.save()
