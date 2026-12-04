"""Piece-rate labour: rate lookup + automatic Labour Production Entries from shop-floor documents."""

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate

from edcon_foundry.utils.common import settings


def get_rate(operation, item_code=None, marking=None, employee=None, contractor=None, on_date=None):
	"""Most specific enabled rate wins: worker > product > marking > operation default."""
	on_date = getdate(on_date)
	best, best_score = None, -1
	for r in frappe.get_all("Foundry Labour Rate Master",
							filters={"operation": operation, "enabled": 1},
							fields=["name", "item_code", "marking", "employee", "contractor", "rate_per_pc", "valid_from"]):
		if r.valid_from and getdate(r.valid_from) > on_date:
			continue
		if r.item_code and r.item_code != item_code:
			continue
		if r.marking and r.marking != marking:
			continue
		if r.employee and r.employee != employee:
			continue
		if r.contractor and r.contractor != contractor:
			continue
		score = (8 if (r.employee or r.contractor) else 0) + (4 if r.item_code else 0) + (2 if r.marking else 0)
		score += getdate(r.valid_from or "2000-01-01").toordinal() / 1e7  # newer wins ties
		if score > best_score:
			best, best_score = r, score
	return flt(best.rate_per_pc) if best else 0


@frappe.whitelist()
def get_rate_api(operation, item_code=None, marking=None, employee=None, contractor=None, on_date=None):
	return get_rate(operation, item_code, marking, employee, contractor, on_date)


def create_entries(source, operation, work_order=None, item_code=None, marking=None, heat=None,
				   link_field="operation_entry"):
	"""One draft Labour Production Entry per worker row (idempotent by source row)."""
	if not operation:
		return
	if not cint(frappe.db.get_value("Foundry Operation Master", operation, "piece_rate_applicable")):
		return
	for w in source.get("workers") or []:
		if w.labour_entry and frappe.db.exists("Foundry Labour Production Entry", w.labour_entry):
			continue
		existing = frappe.db.get_value("Foundry Labour Production Entry",
									   {"source_row": w.name, "docstatus": ["<", 2]}, "name")
		if existing:
			w.db_set("labour_entry", existing, update_modified=False)
			continue
		name_ = w.worker_name or (frappe.db.get_value("Employee", w.employee, "employee_name") if w.employee
								  else w.contractor)
		le = frappe.get_doc({
			"doctype": "Foundry Labour Production Entry",
			"worker_type": w.worker_type, "employee": w.employee, "contractor": w.contractor,
			"worker_name": name_, "posting_date": source.get("posting_date"), "shift": source.get("shift"),
			"company": source.get("company") or settings().company,
			"work_order": work_order, "operation": operation, "item_code": item_code, "marking": marking,
			"heat": heat, link_field: source.name, "source_row": w.name,
			"completed_qty": w.completed_qty,
			"accepted_qty": w.accepted_qty if w.accepted_qty is not None else w.completed_qty,
			"rejected_qty": w.rejected_qty,
		})
		le.insert(ignore_permissions=True)  # stays draft -> Labour Supervisor approves (submits)
		w.db_set("labour_entry", le.name, update_modified=False)


def cancel_entries(source, link_field="operation_entry"):
	for le in frappe.get_all("Foundry Labour Production Entry", filters={link_field: source.name, "docstatus": ["<", 2]},
							 fields=["name", "docstatus", "payment_status"]):
		if le.payment_status == "Paid":
			frappe.throw(_("Labour entry {0} is already paid - cancel the labour payment first").format(le.name))
		doc = frappe.get_doc("Foundry Labour Production Entry", le.name)
		if doc.docstatus == 1:
			doc.flags.ignore_permissions = True
			doc.cancel()
		else:
			frappe.delete_doc("Foundry Labour Production Entry", le.name, ignore_permissions=True)
