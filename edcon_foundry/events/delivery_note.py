"""Delivery Note: only Final-QC approved, unblocked casting lots from Finished Goods can be dispatched."""

import frappe
from frappe import _
from frappe.utils import cint


def validate(doc, method=None):
	if doc.is_return:
		return
	s = frappe.get_cached_doc("Foundry Settings")
	for d in doc.items:
		if not cint(frappe.get_cached_value("Item", d.item_code, "fdy_is_casting")):
			continue
		batch = d.get("batch_no")
		if not batch and d.get("serial_and_batch_bundle"):
			batch = frappe.db.get_value("Serial and Batch Entry", {"parent": d.serial_and_batch_bundle}, "batch_no")
		if not batch:
			frappe.throw(_("Row {0}: select the heat batch of {1} (traceability)").format(d.idx, d.item_code))
		b = frappe.db.get_value("Batch", batch, ["fdy_qc_status", "fdy_heat", "fdy_marking"], as_dict=True)
		if b.fdy_qc_status != "Approved":
			frappe.throw(_("Row {0}: lot {1} is '{2}'. Only Final-QC approved lots can be dispatched.")
						 .format(d.idx, batch, b.fdy_qc_status or "not inspected"), title=_("Dispatch blocked"))
		if s.wh_finished_goods and d.warehouse != s.wh_finished_goods:
			frappe.throw(_("Row {0}: dispatch castings from {1}").format(d.idx, s.wh_finished_goods))
		d.fdy_heat, d.fdy_marking = b.fdy_heat, b.fdy_marking


def _update(doc, status):
	for pe in {d.get("fdy_packing_entry") for d in doc.items if d.get("fdy_packing_entry")}:
		frappe.db.set_value("Foundry Packing Entry", pe, "status", status, update_modified=False)
	from edcon_foundry.foundry_management.doctype.foundry_work_order.foundry_work_order import update_wo_progress

	wos = set()
	for d in doc.items:
		if d.get("batch_no"):
			wo = frappe.db.get_value("Batch", d.batch_no, "fdy_work_order")
			if wo:
				wos.add(wo)
	for wo in wos:
		update_wo_progress(wo)


def on_submit(doc, method=None):
	_update(doc, "Delivered")


def on_cancel(doc, method=None):
	_update(doc, "Packed")
