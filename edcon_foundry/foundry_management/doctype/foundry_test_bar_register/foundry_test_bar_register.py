# Copyright (c) 2026, EDCons Castings and contributors
import frappe
from frappe.model.document import Document


class FoundryTestBarRegister(Document):
	def autoname(self):
		if self.name and self.flags.name_set:
			return
		n = frappe.db.count("Foundry Test Bar Register", {"heat": self.heat}) + 1
		while frappe.db.exists("Foundry Test Bar Register", f"{self.heat}-TB{n}"):
			n += 1
		self.name = f"{self.heat}-TB{n}"
		self.identification = self.identification or self.name
