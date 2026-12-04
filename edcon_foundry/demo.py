"""Demo / acceptance data.

	bench --site <site> execute edcon_foundry.demo.setup_demo
	bench --site <site> execute edcon_foundry.demo.create_demo_sales_order

Creates Metal Grade 10, furnace, test equipment, QC templates, raw materials, 'Casting Product 001'
with A/B/C markings, one customer-supplied and one company-developed pattern, labour rates.
"""

import frappe
from frappe.utils import add_days, nowdate

ITEMS = [
	# code, name, group, uom, batch, inward_qc, material_type, is_casting, rate
	("FDY-PIG-IRON", "Pig Iron", "Raw Material", "Kg", 1, 1, "Pig Iron", 0, 48),
	("FDY-STEEL-SCRAP", "Steel Scrap (HMS)", "Raw Material", "Kg", 1, 1, "Steel Scrap", 0, 38),
	("FDY-FESI", "Ferro Silicon 70%", "Raw Material", "Kg", 1, 1, "Alloy Material", 0, 120),
	("FDY-PAINT-BLK", "Black Bitumen Paint", "Raw Material", "Litre", 0, 0, "Paint", 0, 180),
	("CASTING-001", "Casting Product 001 (Manhole Cover)", "Products", "Nos", 1, 0, None, 1, 0),
]


def _get_or_make(doctype, name, data):
	if frappe.db.exists(doctype, name):
		return frappe.get_doc(doctype, name)
	doc = frappe.get_doc({"doctype": doctype, **data})
	doc.insert(ignore_permissions=True)
	return doc


def setup_demo(company=None):
	s = frappe.get_single("Foundry Settings")
	s.company = company or s.company or frappe.db.get_value("Company", {}, "name")
	s.save(ignore_permissions=True)
	s.setup_defaults()
	for uom in ("Kg", "Litre", "Nos"):
		if not frappe.db.exists("UOM", uom):
			frappe.get_doc({"doctype": "UOM", "uom_name": uom}).insert(ignore_permissions=True)
	for grp in ("Raw Material", "Products"):
		if not frappe.db.exists("Item Group", grp):
			frappe.get_doc({"doctype": "Item Group", "item_group_name": grp, "parent_item_group": "All Item Groups"}).insert()
	_get_or_make("Foundry QC Template", "Pig Iron Inward", {
		"template_name": "Pig Iron Inward", "material_type": "Pig Iron", "require_certificate": 1, "require_chemistry": 1,
		"parameters": [{"parameter": p, "unit": "%", "min_value": a, "max_value": b, "mandatory": 1}
					   for p, a, b in (("C", 3.8, 4.5), ("Si", 1.0, 2.5), ("Mn", 0, 0.8), ("S", 0, 0.05), ("P", 0, 0.15))]})
	_get_or_make("Foundry QC Template", "Steel Scrap Inward", {
		"template_name": "Steel Scrap Inward", "material_type": "Steel Scrap",
		"parameters": [{"parameter": "Free from oil/paint/coating", "parameter_type": "Visual", "mandatory": 1},
					   {"parameter": "No sealed / hollow containers", "parameter_type": "Visual", "mandatory": 1},
					   {"parameter": "Max piece size (mm)", "max_value": 400, "mandatory": 1}]})
	for code, name, grp, uom, batch, qc, mtype, casting, rate in ITEMS:
		_get_or_make("Item", code, {
			"item_code": code, "item_name": name, "item_group": grp, "stock_uom": uom, "is_stock_item": 1,
			"has_batch_no": batch, "create_new_batch": batch, "batch_number_series": f"{code}-.#####" if batch else None,
			"fdy_inward_qc_required": qc, "fdy_material_type": mtype, "fdy_is_casting": casting,
			"valuation_rate": rate, "is_purchase_item": 0 if casting else 1, "is_sales_item": casting,
		})
	frappe.db.set_value("Item", "FDY-PIG-IRON", "fdy_qc_template", "Pig Iron Inward")
	frappe.db.set_value("Item", "FDY-STEEL-SCRAP", "fdy_qc_template", "Steel Scrap Inward")

	g = _get_or_make("Foundry Metal Grade", "Grade 10", {
		"grade_name": "Grade 10", "standard": "IS 210 FG 260 (demo)", "metal_type": "Grey Cast Iron",
		"min_pour_temp": 1340, "max_pour_temp": 1420, "qtm_required": 1, "expected_yield_pct": 94,
		"chemistry": [{"element": e, "min_pct": a, "max_pct": b} for e, a, b in
					  (("C", 3.2, 3.5), ("Si", 1.8, 2.3), ("Mn", 0.5, 0.8), ("S", 0, 0.12), ("P", 0, 0.15))],
		"mechanical": [{"parameter": "Tensile Strength", "unit": "MPa", "min_value": 260},
					   {"parameter": "Hardness", "unit": "HB", "min_value": 180, "max_value": 230}],
	})
	g.ensure_molten_item()
	_get_or_make("Foundry Furnace Register", "IF-1", {"furnace_name": "IF-1", "furnace_type": "Induction",
		"capacity_kg": 1000, "power_rate_per_kwh": 8, "operating_cost_per_hour": 400})
	for name, typ in (("Spectro-1", "Spectrometer"), ("UTM-40T", "UTM (QTM)"), ("Load-Press-600kN", "Load Testing Machine")):
		_get_or_make("Foundry Test Equipment", name, {"equipment_name": name, "equipment_type": typ,
			"calibration_date": nowdate(), "calibration_due_date": add_days(nowdate(), 180)})
	if not frappe.db.exists("Customer", "Demo Municipal Corporation"):
		frappe.get_doc({"doctype": "Customer", "customer_name": "Demo Municipal Corporation", "customer_type": "Company"}).insert()
	if not frappe.db.exists("Supplier", "Demo Metals Pvt Ltd"):
		frappe.get_doc({"doctype": "Supplier", "supplier_name": "Demo Metals Pvt Ltd"}).insert()
	_get_or_make("Foundry Pattern Register", "PAT-001-CUST", {
		"pattern_id": "PAT-001-CUST", "pattern_name": "Cover 001 – customer pattern", "item_code": "CASTING-001",
		"customer": "Demo Municipal Corporation", "ownership": "Customer", "pattern_type": "Metal", "cavities": 1,
		"received_date": nowdate(), "max_life_moulds": 5000})
	_get_or_make("Foundry Pattern Register", "PAT-001-CO", {
		"pattern_id": "PAT-001-CO", "pattern_name": "Cover 001 – company pattern", "item_code": "CASTING-001",
		"ownership": "Company", "pattern_type": "Wooden", "cavities": 1, "development_date": nowdate(),
		"development_cost": 25000, "max_life_moulds": 800})
	if not frappe.db.exists("Foundry Product Specification", {"item_code": "CASTING-001"}):
		frappe.get_doc({
			"doctype": "Foundry Product Specification", "item_code": "CASTING-001", "metal_grade": "Grade 10",
			"casting_weight": 25, "pour_weight": 32, "default_method": "Machine", "default_pattern": "PAT-001-CO",
			"estimated_cost_per_pc": 420, "req_qtm": 1, "req_load_test": 1, "req_painting": 1, "req_dimensional": 1,
			"load_required_kn": 400, "load_hold_seconds": 30, "max_deflection_mm": 1, "load_test_sample_size": 1,
			"paint_type": "Black Bitumen", "visual_after_shakeout": 1,
			"route": [{"operation": "Shot Blasting", "visual_qc_after": 0}, {"operation": "Grinding", "visual_qc_after": 1},
					  {"operation": "Painting", "visual_qc_after": 0}],
		}).insert(ignore_permissions=True)
	for op, rate, marking in (("Grinding", 12, None), ("Grinding", 14, "C"), ("Shot Blasting", 4, None),
							  ("Machine Moulding", 6, None), ("Hand Moulding", 15, None), ("Painting", 5, None)):
		if not frappe.db.exists("Foundry Labour Rate Master", {"operation": op, "marking": marking or ["is", "not set"]}):
			frappe.get_doc({"doctype": "Foundry Labour Rate Master", "operation": op, "marking": marking,
							"rate_per_pc": rate, "valid_from": add_days(nowdate(), -365)}).insert(ignore_permissions=True)
	frappe.db.commit()
	return "Demo masters ready"


def create_demo_sales_order():
	s = frappe.get_single("Foundry Settings")
	so = frappe.get_doc({
		"doctype": "Sales Order", "customer": "Demo Municipal Corporation", "company": s.company,
		"transaction_date": nowdate(), "delivery_date": add_days(nowdate(), 30),
		"items": [{"item_code": "CASTING-001", "qty": 50, "rate": rate, "fdy_marking": m,
				   "delivery_date": add_days(nowdate(), 30), "warehouse": s.wh_finished_goods}
				  for m, rate in (("A", 500), ("B", 550), ("C", 600))],
	})
	so.insert(ignore_permissions=True)
	so.submit()
	frappe.db.commit()
	return so.name
