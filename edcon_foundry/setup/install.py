"""Install / migrate: roles, custom fields on standard ERPNext doctypes, defaults."""

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

ROLES = [
	"Foundry Administrator", "Management Owner", "Sales Manager", "Sales Executive", "Pattern Department",
	"Production Planner", "Store Manager", "Raw Material QC Inspector", "Melting Operator",
	"Furnace Supervisor", "Heat QC Inspector", "Pouring Operator", "Production Supervisor",
	"Grinding Supervisor", "Labour Supervisor", "QTM Testing Operator", "Load Testing Inspector",
	"Visual QC Inspector", "Final QC Manager", "Packing Operator", "Dispatch Manager", "Accounts Manager",
]

MATERIAL_TYPES = (
	"\nPig Iron\nSteel Scrap\nInternal Reusable Scrap\nFoundry Returns\nAlloy Material\nMetal Additive"
	"\nSand\nChemical Additive\nPaint\nConsumable\nOther"
)
BATCH_STATUS = "\nPending\nIn Process\nApproved\nHold\nRejected\nBlocked"


def _f(fieldname, fieldtype, label, insert_after, **kw):
	return {"fieldname": fieldname, "fieldtype": fieldtype, "label": label, "insert_after": insert_after, **kw}


def get_custom_fields():
	so_item = [
		_f("fdy_section", "Section Break", "Foundry Specification", "delivered_by_supplier", collapsible=1),
		_f("fdy_marking", "Select", "Marking", "fdy_section", options="\nA\nB\nC", in_list_view=1, columns=1),
		_f("fdy_product_category", "Link", "Product Category", "fdy_marking", options="Item Group"),
		_f("fdy_drawing_no", "Data", "Customer Drawing No.", "fdy_product_category"),
		_f("fdy_part_no", "Data", "Customer Part No.", "fdy_drawing_no"),
		_f("fdy_revision", "Data", "Customer Revision No.", "fdy_part_no"),
		_f("fdy_metal_grade", "Link", "Metal Grade", "fdy_revision", options="Foundry Metal Grade"),
		_f("fdy_casting_weight", "Float", "Required Casting Weight (kg)", "fdy_metal_grade"),
		_f("fdy_product_spec", "Link", "Product Specification", "fdy_casting_weight",
		   options="Foundry Product Specification"),
		_f("fdy_cb1", "Column Break", "", "fdy_product_spec"),
		_f("fdy_pattern", "Link", "Pattern Reference", "fdy_cb1", options="Foundry Pattern Register"),
		_f("fdy_pattern_by", "Select", "Pattern Provided By", "fdy_pattern", options="\nCompany\nCustomer"),
		_f("fdy_pattern_dev_required", "Check", "Pattern Development Required", "fdy_pattern_by"),
		_f("fdy_pattern_dev_charges", "Currency", "Pattern Development Charges", "fdy_pattern_dev_required",
		   depends_on="fdy_pattern_dev_required"),
		_f("fdy_production_method", "Select", "Production Method", "fdy_pattern_dev_charges",
		   options="\nMachine\nManual"),
		_f("fdy_delivery_priority", "Select", "Delivery Priority", "fdy_production_method",
		   options="Normal\nHigh\nUrgent", default="Normal"),
		_f("fdy_target_production_date", "Date", "Target Production Date", "fdy_delivery_priority"),
		_f("fdy_cb2", "Column Break", "", "fdy_target_production_date"),
		_f("fdy_req_heat_treatment", "Check", "Heat Treatment Required", "fdy_cb2"),
		_f("fdy_req_qtm", "Check", "QTM Testing Required", "fdy_req_heat_treatment"),
		_f("fdy_req_load_test", "Check", "Load Testing Required", "fdy_req_qtm"),
		_f("fdy_req_painting", "Check", "Painting Required", "fdy_req_load_test"),
		_f("fdy_special_quality", "Small Text", "Special Quality Requirements", "fdy_req_painting"),
		_f("fdy_customer_inspection", "Small Text", "Customer Inspection Requirements", "fdy_special_quality"),
		_f("fdy_cb3", "Column Break", "", "fdy_customer_inspection"),
		_f("fdy_estimated_cost", "Currency", "Estimated Mfg Cost / Pc", "fdy_cb3"),
		_f("fdy_estimated_margin_pct", "Percent", "Estimated Margin %", "fdy_estimated_cost", read_only=1),
		_f("fdy_actual_cost", "Currency", "Actual Mfg Cost / Pc", "fdy_estimated_margin_pct", read_only=1,
		   no_copy=1),
		_f("fdy_planned_qty", "Float", "Qty in Foundry Work Orders", "fdy_actual_cost", read_only=1, no_copy=1),
	]
	return {
		"Sales Order Item": so_item,
		"Sales Order": [
			_f("fdy_production_status", "Select", "Foundry Production", "delivery_date",
			   options="\nNot Planned\nPartially Planned\nPlanned\nFrom Stock", read_only=1, no_copy=1,
			   allow_on_submit=1),
		],
		"Item": [
			_f("fdy_section", "Section Break", "Foundry", "description", collapsible=1),
			_f("fdy_material_type", "Select", "Foundry Material Type", "fdy_section", options=MATERIAL_TYPES),
			_f("fdy_inward_qc_required", "Check", "Inward QC Mandatory (place on hold)", "fdy_material_type"),
			_f("fdy_qc_template", "Link", "Inward QC Template", "fdy_inward_qc_required",
			   options="Foundry QC Template"),
			_f("fdy_cb1", "Column Break", "", "fdy_qc_template"),
			_f("fdy_is_casting", "Check", "Is Foundry Casting (Finished Good)", "fdy_cb1"),
			_f("fdy_metal_grade", "Link", "Metal Grade (molten / scrap items)", "fdy_is_casting",
			   options="Foundry Metal Grade"),
		],
		"Batch": [
			_f("fdy_section", "Section Break", "Foundry Traceability", "description"),
			_f("fdy_qc_status", "Select", "Foundry QC Status", "fdy_section", options=BATCH_STATUS,
			   in_list_view=1, in_standard_filter=1),
			_f("fdy_heat", "Link", "Heat No.", "fdy_qc_status", options="Foundry Heat Register",
			   in_standard_filter=1, search_index=1),
			_f("fdy_metal_grade", "Link", "Metal Grade", "fdy_heat", options="Foundry Metal Grade"),
			_f("fdy_reuse_approved", "Check", "Approved for Furnace Reuse", "fdy_metal_grade"),
			_f("fdy_cb1", "Column Break", "", "fdy_reuse_approved"),
			_f("fdy_work_order", "Link", "Foundry Work Order", "fdy_cb1", options="Foundry Work Order",
			   search_index=1),
			_f("fdy_sales_order", "Link", "Sales Order", "fdy_work_order", options="Sales Order"),
			_f("fdy_marking", "Data", "Marking", "fdy_sales_order"),
			_f("fdy_rm_inspection", "Link", "RM Inspection", "fdy_marking", options="Foundry RM Inspection"),
			_f("fdy_concession_ncr", "Link", "Released by Concession (NCR)", "fdy_rm_inspection",
			   options="Foundry Non Conformance Report", read_only=1),
		],
		"Purchase Receipt Item": [
			_f("fdy_rm_inspection", "Link", "Foundry RM Inspection", "quality_inspection",
			   options="Foundry RM Inspection", read_only=1, no_copy=1, allow_on_submit=1),
		],
		"Stock Entry": [
			_f("fdy_section", "Section Break", "Foundry Reference", "remarks", collapsible=1),
			_f("fdy_reference_doctype", "Link", "Foundry Source Type", "fdy_section", options="DocType",
			   read_only=1, no_copy=1),
			_f("fdy_reference_name", "Dynamic Link", "Foundry Source", "fdy_reference_doctype",
			   options="fdy_reference_doctype", read_only=1, no_copy=1, search_index=1),
			_f("fdy_tag", "Data", "Foundry Step", "fdy_reference_name", read_only=1, no_copy=1),
		],
		"Delivery Note Item": [
			_f("fdy_marking", "Data", "Marking", "batch_no", read_only=1),
			_f("fdy_heat", "Data", "Heat No.", "fdy_marking", read_only=1),
			_f("fdy_packing_entry", "Link", "Foundry Packing Entry", "fdy_heat", options="Foundry Packing Entry",
			   read_only=1),
			_f("fdy_package_no", "Data", "Package No.", "fdy_packing_entry", read_only=1),
		],
		"Sales Invoice Item": [
			_f("fdy_marking", "Data", "Marking", "batch_no", read_only=1),
			_f("fdy_heat", "Data", "Heat No.", "fdy_marking", read_only=1),
		],
	}


def make_roles():
	for role in ROLES:
		if not frappe.db.exists("Role", role):
			frappe.get_doc({"doctype": "Role", "role_name": role, "desk_access": 1}).insert(ignore_permissions=True)


def default_settings():
	s = frappe.get_single("Foundry Settings")
	changed = False
	if not s.mould_checklist:
		for cp in ["Correct pattern used", "Mould identification marked", "Sand condition OK",
				   "Core correctly positioned", "Mould venting OK", "No loose sand / cracks in mould",
				   "Mould ready for pouring"]:
			s.append("mould_checklist", {"check_point": cp, "mandatory": 1})
		changed = True
	if not s.company:
		s.company = frappe.defaults.get_global_default("company") or frappe.db.get_value("Company", {}, "name")
		changed = bool(s.company) or changed
	if changed and s.company:
		s.flags.ignore_mandatory = True
		s.save(ignore_permissions=True)


def default_masters():
	ops = [
		("Machine Moulding", "Moulding"), ("Hand Moulding", "Moulding"), ("Core Making", "Core Making"),
		("Shot Blasting", "Shot Blasting"), ("Grinding", "Grinding"), ("Fettling", "Fettling"),
		("Surface Cleaning", "Surface Cleaning"), ("Heat Treatment", "Heat Treatment"),
		("Painting", "Painting"), ("Machining", "Machining"),
	]
	for name, typ in ops:
		if not frappe.db.exists("Foundry Operation Master", name):
			frappe.get_doc({"doctype": "Foundry Operation Master", "operation_name": name,
							"operation_type": typ}).insert(ignore_permissions=True)
	defects = [
		("BH", "Blow Holes", "Internal"), ("POR", "Porosity", "Internal"), ("SI", "Sand Inclusion", "Surface"),
		("SHR", "Shrinkage", "Internal"), ("CS", "Cold Shut", "Surface"), ("MR", "Misrun", "Surface"),
		("CRK", "Crack", "Surface"), ("MS", "Mould Shift", "Dimensional"), ("DIM", "Dimension Out of Tolerance", "Dimensional"),
		("GRD", "Poor Grinding", "Finishing"), ("PNT", "Paint Defect", "Paint"), ("SL", "Slag Inclusion", "Metallurgical"),
		("HC", "Hard Spot / Chill", "Metallurgical"), ("SW", "Swell", "Moulding"),
	]
	for code, name, cat in defects:
		if not frappe.db.exists("Foundry Defect Master", code):
			frappe.get_doc({"doctype": "Foundry Defect Master", "defect_code": code, "defect_name": name,
							"category": cat}).insert(ignore_permissions=True)


def after_install():
	make_roles()
	create_custom_fields(get_custom_fields(), ignore_validate=True)
	default_masters()
	default_settings()
	frappe.db.commit()
	print("EDCons Foundry installed. Open Foundry Settings and click 'Setup Foundry Defaults'.")


def after_migrate():
	make_roles()
	create_custom_fields(get_custom_fields(), ignore_validate=True)
