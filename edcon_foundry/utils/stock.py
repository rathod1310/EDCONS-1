"""Stock Entry helpers.

Every stock movement made by the foundry app goes through `make_stock_entry`, which
 * is idempotent: one (reference doc, tag) pair -> at most one live Stock Entry,
 * stamps fdy_reference_doctype / fdy_reference_name / fdy_tag for traceability,
 * uses standard ERPNext Stock Entry (ledger, valuation and GL stay 100% ERPNext).
"""

import frappe
from frappe import _
from frappe.utils import flt, nowdate, nowtime

from edcon_foundry.utils.common import settings


def existing_entry(ref_doc, tag):
	return frappe.db.get_value(
		"Stock Entry",
		{
			"fdy_reference_doctype": ref_doc.doctype,
			"fdy_reference_name": ref_doc.name,
			"fdy_tag": tag,
			"docstatus": ["<", 2],
		},
		"name",
	)


def _row(d):
	row = {
		"item_code": d["item_code"],
		"qty": flt(d["qty"], 6),
		"s_warehouse": d.get("s_warehouse"),
		"t_warehouse": d.get("t_warehouse"),
		"conversion_factor": 1,
	}
	if d.get("uom"):
		row["uom"] = d["uom"]
	if d.get("batch_no"):
		row["batch_no"] = d["batch_no"]
		row["use_serial_batch_fields"] = 1
	for k in ("basic_rate", "set_basic_rate_manually", "expense_account", "cost_center",
			  "allow_zero_valuation_rate", "is_finished_item", "is_scrap_item"):
		if d.get(k) is not None:
			row[k] = d[k]
	return row


def make_stock_entry(ref_doc, tag, purpose, items, company=None, posting_date=None, posting_time=None,
					 additional_costs=None, remarks=None, manual_rates=None, submit=True):
	"""Create and submit a Stock Entry.

	manual_rates: optional callable(se) -> None, called after the first insert (when ERPNext has
	computed outgoing valuation) so the caller can set incoming basic_rate from actual outgoing value.
	"""
	name = existing_entry(ref_doc, tag)
	if name:
		return name
	items = [i for i in items if flt(i.get("qty")) > 0]
	if not items:
		return None
	company = company or ref_doc.get("company") or settings().company
	se = frappe.new_doc("Stock Entry")
	se.stock_entry_type = purpose
	se.purpose = purpose
	se.company = company
	se.set_posting_time = 1
	se.posting_date = posting_date or ref_doc.get("posting_date") or nowdate()
	se.posting_time = posting_time or nowtime()
	se.fdy_reference_doctype = ref_doc.doctype
	se.fdy_reference_name = ref_doc.name
	se.fdy_tag = tag
	se.remarks = remarks or f"{ref_doc.doctype} {ref_doc.name} - {tag}"
	cc = settings().cost_center
	for d in items:
		row = _row(d)
		if manual_rates and row.get("t_warehouse") and not row.get("s_warehouse") and not row.get("is_finished_item") \
				and not row.get("set_basic_rate_manually"):
			# placeholder so ERPNext does not look up a valuation rate; manual_rates() sets the real one
			row["set_basic_rate_manually"] = 1
			row["basic_rate"] = 1
		if cc and not row.get("cost_center"):
			row["cost_center"] = cc
		se.append("items", row)
	for ac in additional_costs or []:
		if flt(ac.get("amount")) and ac.get("expense_account"):
			se.append("additional_costs", ac)
	se.flags.foundry_internal = True
	se.flags.ignore_permissions = True
	se.insert()
	if manual_rates:
		manual_rates(se)
		se.save()
	if submit:
		se.submit()
	return se.name


def cancel_entries(ref_doc, tags=None):
	"""Cancel all live stock entries created for ref_doc (optionally only some tags)."""
	filters = {
		"fdy_reference_doctype": ref_doc.doctype,
		"fdy_reference_name": ref_doc.name,
		"docstatus": 1,
	}
	if tags:
		filters["fdy_tag"] = ["in", tags]
	for name in frappe.get_all("Stock Entry", filters=filters, pluck="name", order_by="creation desc"):
		se = frappe.get_doc("Stock Entry", name)
		se.flags.foundry_internal = True
		se.flags.ignore_permissions = True
		se.cancel()
	# drafts left behind by errors
	for name in frappe.get_all(
		"Stock Entry",
		filters={"fdy_reference_doctype": ref_doc.doctype, "fdy_reference_name": ref_doc.name, "docstatus": 0},
		pluck="name",
	):
		frappe.delete_doc("Stock Entry", name, ignore_permissions=True, force=True)


def outgoing_value(se):
	return sum(flt(d.basic_amount) for d in se.items if d.s_warehouse and not d.t_warehouse)


def entry_value(se_name, outgoing=True):
	if not se_name:
		return 0
	if outgoing:
		cond = "ifnull(s_warehouse,'')!='' and ifnull(t_warehouse,'')=''"
	else:
		cond = "ifnull(t_warehouse,'')!='' and ifnull(s_warehouse,'')=''"
	v = frappe.db.sql(f"select sum(amount) from `tabStock Entry Detail` where parent=%s and {cond}", se_name)
	return flt(v[0][0]) if v else 0


def item_rate(item_code, warehouse, batch_no=None):
	"""Current valuation rate (for display / estimates only)."""
	if batch_no:
		rate = frappe.db.sql(
			"""select sum(sle.stock_value_difference) / nullif(sum(sle.actual_qty),0)
			from `tabStock Ledger Entry` sle
			left join `tabSerial and Batch Entry` sbe on sbe.parent = sle.serial_and_batch_bundle
			where sle.item_code=%s and sle.is_cancelled=0 and (sle.batch_no=%s or sbe.batch_no=%s) and sle.warehouse=%s""",
			(item_code, batch_no, batch_no, warehouse),
		)
		if rate and rate[0][0]:
			return flt(rate[0][0])
	val = frappe.db.get_value("Bin", {"item_code": item_code, "warehouse": warehouse}, "valuation_rate")
	return flt(val) or flt(frappe.get_cached_value("Item", item_code, "valuation_rate"))


def require_stock(item_code, warehouse, qty, batch_no=None, label=None):
	from edcon_foundry.utils.common import batch_qty

	if batch_no:
		available = batch_qty(batch_no, warehouse=warehouse, item_code=item_code)
	else:
		available = flt(frappe.db.get_value("Bin", {"item_code": item_code, "warehouse": warehouse}, "actual_qty"))
	if flt(qty) - available > 0.0001:
		frappe.throw(
			_("{0}: only {1} available of {2}{3} in {4}, required {5}.").format(
				label or _("Insufficient stock"),
				flt(available, 3),
				item_code,
				f" / batch {batch_no}" if batch_no else "",
				warehouse,
				flt(qty, 3),
			)
		)
	return available
