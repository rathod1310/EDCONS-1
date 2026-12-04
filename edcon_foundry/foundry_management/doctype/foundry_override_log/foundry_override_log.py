# Copyright (c) 2026, EDCons Castings and contributors
import frappe
from frappe import _
from frappe.model.document import Document


class FoundryOverrideLog(Document):
	"""Immutable audit record of every controlled override."""

	def validate(self):
		if not self.is_new():
			frappe.throw(_("Override logs cannot be edited"))

	def on_trash(self):
		if frappe.session.user != "Administrator":
			frappe.throw(_("Override logs cannot be deleted"))
