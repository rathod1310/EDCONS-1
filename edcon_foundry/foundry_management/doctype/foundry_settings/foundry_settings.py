# Copyright (c) 2026, EDCons Castings and contributors
import frappe
from frappe import _
from frappe.model.document import Document

WAREHOUSES = [
	("wh_rm_qc_hold", "RM QC Hold"),
	("wh_rm_store", "RM Store"),
	("wh_rm_rejected", "RM Rejected"),
	("wh_melting", "Melting Shop"),
	("wh_casting_wip", "Casting WIP"),
	("wh_finished_goods", "Finished Goods - Foundry"),
	("wh_rejected_castings", "Rejected Castings"),
	("wh_scrap_yard", "Scrap Yard"),
	("wh_sand_store", "Sand Store"),
	("wh_reclaimed_sand", "Reclaimed Sand Hold"),
]

ITEMS = [
	("item_runner_riser_scrap", "FDY-SCRAP-RR", "Runner & Riser Scrap", "Foundry Scrap", 1, "Internal Reusable Scrap"),
	("item_rejected_casting_scrap", "FDY-SCRAP-REJ", "Rejected Casting Scrap", "Foundry Scrap", 1, "Internal Reusable Scrap"),
	("item_furnace_residual", "FDY-SCRAP-PIG", "Furnace Residual Metal / Pigs", "Foundry Scrap", 1, "Foundry Returns"),
	("item_iron_particles", "FDY-SCRAP-FE", "Iron Particles (Magnetic)", "Foundry Scrap", 1, "Internal Reusable Scrap"),
	("item_used_sand", "FDY-SAND-MOULD", "Moulding Sand", "Foundry Sand", 0, "Sand"),
	("item_reclaimed_sand", "FDY-SAND-RECL", "Reclaimed Sand", "Foundry Sand", 0, "Sand"),
]


class FoundrySettings(Document):
	def on_update(self):
		frappe.clear_document_cache("Foundry Settings", "Foundry Settings")

	@frappe.whitelist()
	def setup_defaults(self):
		"""One-click setup of warehouses, item groups and system items for the company."""
		frappe.only_for(("Foundry Administrator", "System Manager"))
		if not self.company:
			frappe.throw(_("Select the Company first"))
		abbr = frappe.get_cached_value("Company", self.company, "abbr")
		root = frappe.db.get_value("Warehouse", {"company": self.company, "is_group": 1,
												  "parent_warehouse": ["in", ["", None]]}, "name")
		group = f"Foundry - {abbr}"
		if not frappe.db.exists("Warehouse", group):
			frappe.get_doc({"doctype": "Warehouse", "warehouse_name": "Foundry", "is_group": 1,
							"company": self.company, "parent_warehouse": root}).insert(ignore_permissions=True)
		for field, wname in WAREHOUSES:
			full = f"{wname} - {abbr}"
			if not frappe.db.exists("Warehouse", full):
				frappe.get_doc({"doctype": "Warehouse", "warehouse_name": wname, "company": self.company,
								"parent_warehouse": group}).insert(ignore_permissions=True)
			if not self.get(field):
				self.set(field, full)

		for grp in ("Foundry Scrap", "Foundry Sand", "Molten Metal"):
			if not frappe.db.exists("Item Group", grp):
				frappe.get_doc({"doctype": "Item Group", "item_group_name": grp,
								"parent_item_group": "All Item Groups"}).insert(ignore_permissions=True)
		if not self.molten_item_group:
			self.molten_item_group = "Molten Metal"
		uom = "Kg" if frappe.db.exists("UOM", "Kg") else "Nos"
		for field, code, name, grp, batch, mtype in ITEMS:
			if not frappe.db.exists("Item", code):
				frappe.get_doc({
					"doctype": "Item", "item_code": code, "item_name": name, "item_group": grp,
					"stock_uom": uom, "is_stock_item": 1, "has_batch_no": batch,
					"valuation_rate": self.scrap_valuation_rate or 25, "fdy_material_type": mtype,
					"include_item_in_manufacturing": 1,
				}).insert(ignore_permissions=True)
			if not self.get(field):
				self.set(field, code)
		if not self.cost_center:
			self.cost_center = frappe.get_cached_value("Company", self.company, "cost_center")
		if not self.metal_loss_account:
			self.metal_loss_account = frappe.get_cached_value("Company", self.company, "stock_adjustment_account")
		if not self.rejection_loss_account:
			self.rejection_loss_account = frappe.get_cached_value("Company", self.company, "stock_adjustment_account")
		if not self.melting_cost_account:
			self.melting_cost_account = frappe.get_cached_value(
				"Company", self.company, "expenses_included_in_valuation")
		if not self.consumption_account:
			self.consumption_account = frappe.get_cached_value("Company", self.company, "stock_adjustment_account")
		self.save()
		# molten items for existing grades
		for g in frappe.get_all("Foundry Metal Grade", pluck="name"):
			frappe.get_doc("Foundry Metal Grade", g).ensure_molten_item()
		frappe.msgprint(_("Foundry warehouses, item groups and system items are ready."), indicator="green")
		return True
