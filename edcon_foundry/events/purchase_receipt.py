"""Purchase Receipt: inward material goes to QC Hold and an RM Inspection is created automatically."""

import frappe
from frappe import _
from frappe.utils import cint


def _qc_items(doc):
	for d in doc.items:
		if cint(frappe.get_cached_value("Item", d.item_code, "fdy_inward_qc_required")):
			yield d


def before_validate(doc, method=None):
	s = frappe.get_cached_doc("Foundry Settings")
	if not cint(s.auto_place_rm_on_hold) or not s.wh_rm_qc_hold or doc.is_return:
		return
	if s.company and doc.company != s.company:
		return
	for d in _qc_items(doc):
		if d.warehouse != s.wh_rm_qc_hold:
			d.warehouse = s.wh_rm_qc_hold


def _batch_of(d):
	if d.get("batch_no"):
		return d.batch_no
	if d.get("serial_and_batch_bundle"):
		return frappe.db.get_value("Serial and Batch Entry", {"parent": d.serial_and_batch_bundle}, "batch_no")


def on_submit(doc, method=None):
	if doc.is_return:
		return
	s = frappe.get_cached_doc("Foundry Settings")
	made = []
	for d in _qc_items(doc):
		if frappe.db.exists("Foundry RM Inspection", {"pr_item": d.name, "docstatus": ["<", 2]}):
			continue
		batch = _batch_of(d)
		if batch:
			frappe.db.set_value("Batch", batch, "fdy_qc_status", "Pending", update_modified=False)
		item = frappe.get_cached_value("Item", d.item_code, ["fdy_material_type", "fdy_qc_template", "item_group"], as_dict=True)
		template = item.fdy_qc_template or frappe.db.get_value(
			"Foundry QC Template", {"material_type": item.fdy_material_type}, "name") or frappe.db.get_value(
			"Foundry QC Template", {"item_group": item.item_group}, "name")
		insp = frappe.get_doc({
			"doctype": "Foundry RM Inspection", "purchase_receipt": doc.name, "pr_item": d.name,
			"supplier": doc.supplier, "company": doc.company, "item_code": d.item_code,
			"material_type": item.fdy_material_type, "batch_no": batch, "received_qty": d.stock_qty,
			"uom": d.stock_uom, "hold_warehouse": d.warehouse, "template": template,
			"supplier_batch_no": d.get("supplier_batch_no") or None, "inspector": None,
		})
		insp.flags.ignore_mandatory = True
		insp.insert(ignore_permissions=True)
		frappe.db.set_value("Purchase Receipt Item", d.name, "fdy_rm_inspection", insp.name, update_modified=False)
		made.append(insp.name)
	if made:
		frappe.msgprint(_("Material placed on QC HOLD. Inward inspections created: {0}").format(", ".join(made)),
						indicator="blue", alert=True)


def on_cancel(doc, method=None):
	for insp in frappe.get_all("Foundry RM Inspection", {"purchase_receipt": doc.name}, ["name", "docstatus"]):
		if insp.docstatus == 1:
			frappe.throw(_("Cancel inward inspection {0} first").format(insp.name))
		if insp.docstatus == 0:
			frappe.delete_doc("Foundry RM Inspection", insp.name, ignore_permissions=True, force=True)
