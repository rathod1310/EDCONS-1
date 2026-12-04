# Copyright (c) 2026, EDCons Castings and contributors
"""Packing of QC-approved finished goods + Delivery Note creation (batch, marking, heat carried over)."""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from edcon_foundry.utils.common import batch_qty, settings


def packed_not_delivered(batch, exclude=None):
	return flt(frappe.db.sql("""select sum(i.qty) from `tabFoundry Packing Item` i
		join `tabFoundry Packing Entry` e on e.name=i.parent
		where e.docstatus=1 and e.status='Packed' and i.batch_no=%s and e.name!=%s""", (batch, exclude or ""))[0][0])


class FoundryPackingEntry(Document):
	def validate(self):
		s = settings()
		so_customer = frappe.db.get_value("Sales Order", self.sales_order, "customer")
		for r in self.items:
			b = frappe.db.get_value("Batch", r.batch_no, ["item", "fdy_qc_status", "fdy_work_order", "fdy_heat",
														  "fdy_marking", "fdy_sales_order"], as_dict=True)
			if b.item != r.item_code:
				frappe.throw(_("Row {0}: batch {1} is not of {2}").format(r.idx, r.batch_no, r.item_code))
			if b.fdy_qc_status != "Approved":  # rule 13
				frappe.throw(_("Row {0}: batch {1} is '{2}' - only Final-QC approved lots can be packed")
							 .format(r.idx, r.batch_no, b.fdy_qc_status))
			r.work_order = r.work_order or b.fdy_work_order
			r.heat, r.marking = b.fdy_heat, b.fdy_marking
			r.warehouse = s.wh_finished_goods
			wo_so = frappe.db.get_value("Foundry Work Order", r.work_order, ["sales_order", "sales_order_item"], as_dict=True)
			if wo_so.sales_order and wo_so.sales_order != self.sales_order:
				frappe.msgprint(_("Row {0}: lot was produced for {1}; packing it against {2}").format(
					r.idx, wo_so.sales_order, self.sales_order), indicator="orange", alert=True)
				r.so_detail = frappe.db.get_value("Sales Order Item", {"parent": self.sales_order, "item_code": r.item_code,
																	   "fdy_marking": r.marking or ""}, "name")
			else:
				r.so_detail = wo_so.sales_order_item
			if not r.so_detail:
				frappe.throw(_("Row {0}: no matching line (item + marking) in {1}").format(r.idx, self.sales_order))
			free = batch_qty(r.batch_no, s.wh_finished_goods, r.item_code) - packed_not_delivered(r.batch_no, self.name)
			if flt(r.qty) > free + 0.0001:
				frappe.throw(_("Row {0}: only {1} approved pcs of {2} are free to pack").format(r.idx, free, r.batch_no))
			if not flt(r.package_weight):
				cw = flt(frappe.db.get_value("Foundry Work Order", r.work_order, "casting_weight"))
				r.package_weight = flt(r.qty) * cw
		self.customer = so_customer
		self.total_qty = sum(flt(r.qty) for r in self.items)
		self.total_weight = sum(flt(r.package_weight) for r in self.items)

	@frappe.whitelist()
	def get_items(self):
		s = settings()
		self.set("items", [])
		wos = frappe.get_all("Foundry Work Order", {"sales_order": self.sales_order, "docstatus": 1}, pluck="name")
		for b in frappe.get_all("Batch", {"fdy_work_order": ["in", wos or [""]], "fdy_qc_status": "Approved"},
								["name", "item", "fdy_work_order"]):
			free = batch_qty(b.name, s.wh_finished_goods, b.item) - packed_not_delivered(b.name, self.name)
			if free > 0:
				self.append("items", {"work_order": b.fdy_work_order, "item_code": b.item, "batch_no": b.name, "qty": free})
		if not self.items:
			frappe.msgprint(_("No QC-approved stock waiting to be packed for {0}").format(self.sales_order))
		return self

	def on_submit(self):
		for r in self.items:
			r.db_set("package_no", f"{self.name}-{r.idx:03d}")
		self.db_set("status", "Packed")
		self._refresh()

	def before_cancel(self):
		if self.delivery_note and frappe.db.get_value("Delivery Note", self.delivery_note, "docstatus") == 1:
			frappe.throw(_("Cancel Delivery Note {0} first").format(self.delivery_note))

	def on_cancel(self):
		self._refresh()

	def _refresh(self):
		from edcon_foundry.foundry_management.doctype.foundry_work_order.foundry_work_order import update_wo_progress

		for wo in {r.work_order for r in self.items if r.work_order}:
			update_wo_progress(wo)

	@frappe.whitelist()
	def make_delivery_note(self):
		if self.docstatus != 1:
			frappe.throw(_("Submit the packing entry first"))
		if self.delivery_note and frappe.db.get_value("Delivery Note", self.delivery_note, "docstatus") < 2:
			return self.delivery_note
		from erpnext.selling.doctype.sales_order.sales_order import make_delivery_note

		dn = make_delivery_note(self.sales_order)
		template = {d.so_detail: d.as_dict() for d in dn.items}
		dn.set("items", [])
		s = settings()
		for r in self.items:
			base = dict(template.get(r.so_detail) or {})
			if not base:
				frappe.throw(_("Sales order line for {0} is already fully delivered").format(r.item_code))
			for k in ("name", "idx", "parent", "parentfield", "parenttype", "docstatus", "serial_and_batch_bundle"):
				base.pop(k, None)
			base.update({"qty": r.qty, "stock_qty": flt(r.qty) * flt(base.get("conversion_factor") or 1), "batch_no": r.batch_no, "use_serial_batch_fields": 1,
						 "warehouse": s.wh_finished_goods, "fdy_marking": r.marking, "fdy_heat": r.heat,
						 "fdy_packing_entry": self.name, "fdy_package_no": r.package_no})
			dn.append("items", base)
		dn.flags.ignore_permissions = True
		dn.insert()
		self.db_set("delivery_note", dn.name)
		return dn.name
