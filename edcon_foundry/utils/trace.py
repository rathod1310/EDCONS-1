"""Batch / heat status engine (single source of truth for 'can this lot be released?')."""

import frappe
from frappe.utils import flt


def effective_results(doctype, filters):
	"""Latest results after retests: a test referenced by another test's retest_of is superseded."""
	tests = frappe.get_all(doctype, filters={**filters, "docstatus": 1},
						   fields=["name", "result", "retest_of"], order_by="creation asc")
	superseded = {t.retest_of for t in tests if t.retest_of}
	return [t for t in tests if t.name not in superseded]


def heat_mech_status(heat):
	h = frappe.db.get_value("Foundry Heat Register", heat, ["metal_grade"], as_dict=True)
	required = frappe.db.get_value("Foundry Metal Grade", h.metal_grade, "qtm_required")
	if not required:
		required = frappe.db.sql("""select count(*) from `tabFoundry Heat Allocation` a
			join `tabFoundry Work Order` w on w.name=a.work_order where a.parent=%s and w.req_qtm=1""", heat)[0][0]
	eff = effective_results("Foundry QTM Test Result", {"heat": heat})
	if any(t.result == "Fail" for t in eff):
		return "Failed"
	if any(t.result == "Pass" for t in eff):
		return "Passed"
	return "Pending" if required else "Not Required"


def refresh_heat_mech_status(heat):
	status = heat_mech_status(heat)
	frappe.db.set_value("Foundry Heat Register", heat, "mech_test_status", status, update_modified=False)
	for b in frappe.get_all("Batch", filters={"fdy_heat": heat, "fdy_work_order": ["is", "set"]}, pluck="name"):
		recompute_batch_status(b)
	return status


def recompute_batch_status(batch):
	"""Casting batch status: Blocked (failed mandatory test, no concession) / Approved / In Process."""
	b = frappe.db.get_value("Batch", batch, ["fdy_heat", "fdy_work_order", "fdy_concession_ncr"], as_dict=True)
	if not b or not b.fdy_work_order:
		return
	blocked = False
	if b.fdy_heat:
		if frappe.db.get_value("Foundry Heat Register", b.fdy_heat, "mech_test_status") == "Failed":
			blocked = True
		if frappe.db.get_value("Foundry Heat Register", b.fdy_heat, "heat_qc_status") == "Rejected":
			blocked = True
	if any(t.result == "Fail" for t in effective_results("Foundry Load Test", {"batch_no": batch})):
		blocked = True
	if blocked and b.fdy_concession_ncr:
		blocked = False
	if blocked:
		status = "Blocked"
	elif flt(frappe.db.sql("""select sum(approved_qty) from `tabFoundry Final QC`
			where docstatus=1 and batch_no=%s""", batch)[0][0]) > 0:
		status = "Approved"
	else:
		status = "In Process"
	frappe.db.set_value("Batch", batch, "fdy_qc_status", status, update_modified=False)
	return status


@frappe.whitelist()
def affected_by_heat(heat):
	"""Everything affected by a heat: batches, work orders, sales orders, customers, deliveries."""
	frappe.has_permission("Foundry Heat Register", "read", heat, throw=True)
	batches = frappe.get_all("Batch", filters={"fdy_heat": heat, "fdy_work_order": ["is", "set"]},
							 fields=["name", "item", "fdy_work_order", "fdy_sales_order", "fdy_marking", "fdy_qc_status"])
	for b in batches:
		b.customer = frappe.db.get_value("Sales Order", b.fdy_sales_order, "customer") if b.fdy_sales_order else None
		b.delivered = frappe.db.sql("""select group_concat(distinct dn.name), sum(dni.qty)
			from `tabDelivery Note Item` dni join `tabDelivery Note` dn on dn.name=dni.parent
			where dn.docstatus=1 and dni.batch_no=%s""", b.name)[0]
	return batches
