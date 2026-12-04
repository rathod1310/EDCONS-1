"""Guard rails on manual Stock Entries so nobody can bypass foundry QC through the stock module."""

import frappe
from frappe import _
from frappe.utils import cint

CONSUMING = ("Material Issue", "Manufacture", "Repack", "Material Consumption for Manufacture",
			 "Send to Subcontractor", "Material Transfer for Manufacture")
BLOCKED_BATCH = ("Rejected", "Blocked", "Hold", "Pending")


def validate(doc, method=None):
	if doc.flags.get("foundry_internal") or doc.get("fdy_reference_doctype"):
		return
	s = frappe.get_cached_doc("Foundry Settings")
	if not s.company or (doc.company and doc.company != s.company):
		return
	hold_wh = {w for w in (s.wh_rm_qc_hold, s.wh_rm_rejected, s.wh_rejected_castings, s.wh_reclaimed_sand,
						   s.wh_scrap_yard) if w}
	for d in doc.items:
		if d.s_warehouse in hold_wh and doc.purpose in CONSUMING:
			frappe.throw(_("Row {0}: {1} is a QC hold / rejection warehouse. Material there cannot be consumed "
						   "(no unapproved material consumption).").format(d.idx, d.s_warehouse))
		if d.s_warehouse == s.wh_rm_qc_hold and d.t_warehouse == s.wh_rm_store:
			frappe.throw(_("Row {0}: release from QC Hold only through Foundry RM Inspection").format(d.idx))
		if d.t_warehouse == s.wh_finished_goods and cint(frappe.get_cached_value("Item", d.item_code, "fdy_is_casting")):
			frappe.throw(_("Row {0}: castings enter Finished Goods only through Foundry Final QC").format(d.idx))
		if d.s_warehouse in (s.wh_melting,) or d.t_warehouse in (s.wh_melting,):
			frappe.throw(_("Row {0}: the Melting Shop warehouse is controlled by the Heat Register").format(d.idx))
		batch = d.get("batch_no")
		if batch and doc.purpose in CONSUMING:
			st = frappe.db.get_value("Batch", batch, "fdy_qc_status")
			if st in BLOCKED_BATCH:
				frappe.throw(_("Row {0}: batch {1} is '{2}' and cannot be consumed").format(d.idx, batch, st))
