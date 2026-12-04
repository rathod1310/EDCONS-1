"""Sales Order: auto-fill foundry specification per line (enter once, carry forward everywhere)."""

import frappe
from frappe import _
from frappe.utils import cint, flt

from edcon_foundry.utils.common import check_pattern, get_product_spec


def validate(doc, method=None):
	for d in doc.items:
		spec_name = d.get("fdy_product_spec") or get_product_spec(d.item_code, doc.customer, d.get("fdy_marking"))
		if not spec_name:
			continue
		sp = frappe.get_cached_doc("Foundry Product Specification", spec_name)
		d.fdy_product_spec = spec_name
		d.fdy_metal_grade = d.get("fdy_metal_grade") or sp.metal_grade
		d.fdy_casting_weight = d.get("fdy_casting_weight") or sp.casting_weight
		d.fdy_product_category = d.get("fdy_product_category") or sp.product_category
		d.fdy_drawing_no = d.get("fdy_drawing_no") or sp.drawing_no
		d.fdy_revision = d.get("fdy_revision") or sp.drawing_revision
		d.fdy_production_method = d.get("fdy_production_method") or sp.default_method
		if not d.get("fdy_pattern"):
			d.fdy_pattern = sp.default_pattern or frappe.db.get_value(
				"Foundry Pattern Register", {"item_code": d.item_code, "status": "Active"}, "name")
		if d.fdy_pattern and not d.get("fdy_pattern_by"):
			d.fdy_pattern_by = frappe.db.get_value("Foundry Pattern Register", d.fdy_pattern, "ownership")
		if not d.fdy_pattern:
			d.fdy_pattern_dev_required = 1
		for f in ("req_heat_treatment", "req_qtm", "req_load_test", "req_painting"):
			d.set(f"fdy_{f}", cint(d.get(f"fdy_{f}")) or cint(sp.get(f)))
		d.fdy_special_quality = d.get("fdy_special_quality") or sp.special_requirements
		d.fdy_customer_inspection = d.get("fdy_customer_inspection") or sp.customer_inspection
		d.fdy_estimated_cost = d.get("fdy_estimated_cost") or sp.estimated_cost_per_pc
		if flt(d.rate) and flt(d.fdy_estimated_cost):
			d.fdy_estimated_margin_pct = (flt(d.rate) - flt(d.fdy_estimated_cost)) / flt(d.rate) * 100
			if d.fdy_estimated_margin_pct < 0:
				frappe.msgprint(_("Row {0}: {1} marking {2} is priced below estimated cost").format(
					d.idx, d.item_code, d.fdy_marking or "-"), indicator="orange", alert=True)


def on_submit(doc, method=None):
	need = []
	for d in doc.items:
		if not d.get("fdy_product_spec"):
			continue
		if d.get("fdy_pattern"):
			problem = check_pattern(d.fdy_pattern, throw=False)
			if problem != "OK":
				frappe.msgprint(_("Row {0}: {1}").format(d.idx, problem), indicator="orange")
		need.append(f"{d.item_code} {d.get('fdy_marking') or ''} × {flt(d.qty)}")
	if need:
		doc.db_set("fdy_production_status", "Not Planned", update_modified=False)
		frappe.msgprint(_("Foundry production required for: {0}.<br>Use <b>Create → Foundry Work Orders</b> or the "
						  "Foundry Production Plan.").format(", ".join(need)), title=_("Production needed"))
