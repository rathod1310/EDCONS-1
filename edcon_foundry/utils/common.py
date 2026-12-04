"""Shared helpers: settings, QC evaluation, overrides, batches, weights."""

import frappe
from frappe import _
from frappe.utils import cint, flt, now_datetime

OVERRIDE_DEFAULT_ROLES = ("Foundry Administrator", "Management Owner")

# Batch QC states stored on Batch.fdy_qc_status
BATCH_OK = "Approved"
BATCH_BLOCKING = ("Rejected", "Blocked", "Hold", "Pending")


def settings():
	return frappe.get_cached_doc("Foundry Settings")


def get_setting(fieldname, required=True, label=None):
	value = settings().get(fieldname)
	if required and not value:
		frappe.throw(
			_("Please set <b>{0}</b> in Foundry Settings first.").format(
				label or frappe.unscrub(fieldname)
			),
			title=_("Foundry Settings incomplete"),
		)
	return value


def wh(key):
	"""Warehouse shortcut: wh('melting') -> Foundry Settings.wh_melting"""
	return get_setting(f"wh_{key}")


# --------------------------------------------------------------------- QC
def evaluate_readings(rows):
	"""Set Pass/Fail/Not Tested on Foundry QC Reading rows.

	Returns 'Within Spec', 'Out of Spec' or 'Incomplete'. A reading of exactly 0
	with no observation is treated as *not tested* - the system never invents a value.
	"""
	incomplete = False
	failed = False
	for r in rows:
		has_value = r.reading not in (None, "") and not (flt(r.reading) == 0 and not r.observation)
		if not has_value:
			if r.observation and not (r.min_value or r.max_value):
				r.result = "Pass" if r.observation.strip().lower() in ("ok", "pass", "yes", "accepted") else "Fail"
				failed = failed or (r.result == "Fail" and cint(r.mandatory))
				continue
			r.result = "Not Tested"
			if cint(r.mandatory):
				incomplete = True
			continue
		val = flt(r.reading, 6)
		ok = True
		if r.min_value not in (None, "") and flt(r.min_value) and val < flt(r.min_value):
			ok = False
		if r.max_value not in (None, "") and flt(r.max_value) and val > flt(r.max_value):
			ok = False
		r.result = "Pass" if ok else "Fail"
		if not ok and cint(r.mandatory):
			failed = True
	if failed:
		return "Out of Spec"
	if incomplete:
		return "Incomplete"
	return "Within Spec"


def can_override(user=None):
	user = user or frappe.session.user
	if user == "Administrator":
		return True
	roles = set(frappe.get_roles(user))
	allowed = set(OVERRIDE_DEFAULT_ROLES)
	extra = frappe.db.get_single_value("Foundry Settings", "override_role")
	if extra:
		allowed.add(extra)
	return bool(roles & allowed)


def record_override(doc, rule, reason):
	"""Controlled override: only permitted roles, mandatory reason, permanent log."""
	if not (reason or "").strip():
		frappe.throw(_("A reason is mandatory to override: {0}").format(rule))
	if not can_override():
		frappe.throw(
			_("You are not allowed to override: {0}. Ask a Foundry Administrator / Management Owner.").format(rule),
			frappe.PermissionError,
		)
	frappe.get_doc(
		{
			"doctype": "Foundry Override Log",
			"reference_doctype": doc.doctype,
			"reference_name": doc.name,
			"rule": rule,
			"reason": reason,
			"user": frappe.session.user,
			"timestamp": now_datetime(),
		}
	).insert(ignore_permissions=True)


def make_ncr(source_doc, ncr_type, description, **kw):
	ncr = frappe.get_doc(
		{
			"doctype": "Foundry Non Conformance Report",
			"ncr_type": ncr_type,
			"source_doctype": source_doc.doctype,
			"source_name": source_doc.name,
			"description": description,
			**kw,
		}
	)
	ncr.flags.ignore_mandatory = True  # disposition is decided later by QC manager
	ncr.insert(ignore_permissions=True)
	frappe.msgprint(_("Non-Conformance Report {0} created.").format(frappe.bold(ncr.name)), alert=True)
	return ncr.name


# --------------------------------------------------------------------- weights
def weight_kg(item_code, qty):
	"""Convert a stock qty to kg using stock UOM or Item.weight_per_unit."""
	uom, wpu, wuom = frappe.get_cached_value("Item", item_code, ["stock_uom", "weight_per_unit", "weight_uom"])
	u = (uom or "").strip().lower()
	if u in ("kg", "kgs", "kilogram", "kilograms"):
		return flt(qty, 3)
	if u in ("tonne", "ton", "mt", "metric ton", "metric tonne"):
		return flt(qty) * 1000
	if u in ("gram", "g", "gm"):
		return flt(qty) / 1000
	if flt(wpu):
		factor = 1000 if (wuom or "").lower() in ("tonne", "mt") else 1
		return flt(qty) * flt(wpu) * factor
	frappe.throw(
		_("Cannot convert {0} of {1} to kg. Use stock UOM 'Kg' or set Weight Per Unit on the item.").format(
			qty, item_code
		)
	)


# --------------------------------------------------------------------- batches
def ensure_batch(item_code, batch_id, **fields):
	"""Create (or fetch) a Batch with a predictable ID and foundry trace fields."""
	if not cint(frappe.get_cached_value("Item", item_code, "has_batch_no")):
		frappe.throw(
			_("Item {0} must have 'Has Batch No' enabled for heat traceability. "
			  "Enable it in the Item master (Inventory section).").format(frappe.bold(item_code))
		)
	if frappe.db.exists("Batch", batch_id):
		if fields:
			frappe.db.set_value("Batch", batch_id, fields, update_modified=False)
		return batch_id
	doc = frappe.get_doc({"doctype": "Batch", "item": item_code, "batch_id": batch_id, **fields})
	doc.insert(ignore_permissions=True)
	return doc.name


def set_batch_status(batch_no, status):
	if batch_no and frappe.db.exists("Batch", batch_no):
		frappe.db.set_value("Batch", batch_no, "fdy_qc_status", status, update_modified=False)


def batch_qty(batch_no, warehouse=None, item_code=None):
	if not batch_no:
		return 0
	from erpnext.stock.doctype.batch.batch import get_batch_qty

	return flt(get_batch_qty(batch_no=batch_no, warehouse=warehouse, item_code=item_code) or 0)


def get_product_spec(item_code, customer=None, marking=None):
	"""Best match: item+customer+marking > item+customer > item+marking > item."""
	specs = frappe.get_all(
		"Foundry Product Specification",
		filters={"item_code": item_code, "enabled": 1},
		fields=["name", "customer", "marking"],
	)
	best, best_score = None, -1
	for s in specs:
		if s.customer and s.customer != customer:
			continue
		if s.marking and s.marking != marking:
			continue
		score = (2 if s.customer else 0) + (1 if s.marking else 0)
		if score > best_score:
			best, best_score = s.name, score
	return best


PATTERN_USABLE = ("Active",)


def check_pattern(pattern, throw=True):
	if not pattern:
		return None
	status, condition, life, used = frappe.db.get_value(
		"Foundry Pattern Register", pattern, ["status", "condition", "max_life_moulds", "usage_count"]
	)
	problem = None
	if status not in PATTERN_USABLE:
		problem = _("Pattern {0} is {1}").format(pattern, status)
	elif condition == "Damaged":
		problem = _("Pattern {0} is marked Damaged").format(pattern)
	elif cint(life) and cint(used) >= cint(life):
		problem = _("Pattern {0} has reached its rated life ({1} moulds)").format(pattern, life)
	if problem and throw:
		frappe.throw(problem + ". " + _("Repair / re-certify it in the Pattern Register before production."))
	return problem or "OK"
