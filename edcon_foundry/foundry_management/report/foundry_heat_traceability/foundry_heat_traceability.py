# Copyright (c) 2026, EDCons Castings and contributors
import frappe
from frappe import _


def execute(filters=None):
	filters = filters or {}
	heat = filters.get("heat")
	if not heat:
		frappe.throw(_("Select a Heat No."))
	cols = [
		{"label": _("Stage"), "fieldname": "stage", "fieldtype": "Data", "width": 150},
		{"label": _("Document"), "fieldname": "doc", "fieldtype": "Dynamic Link", "options": "dt", "width": 190},
		{"label": _("Type"), "fieldname": "dt", "fieldtype": "Data", "width": 180, "hidden": 1},
		{"label": _("Detail"), "fieldname": "detail", "fieldtype": "Data", "width": 280},
		{"label": _("Qty / kg"), "fieldname": "qty", "fieldtype": "Float", "width": 100},
		{"label": _("Status / Result"), "fieldname": "status", "fieldtype": "Data", "width": 130},
		{"label": _("Customer"), "fieldname": "customer", "fieldtype": "Link", "options": "Customer", "width": 160},
	]
	rows = []
	add = lambda stage, dt, doc, detail, qty=None, status=None, customer=None: rows.append(
		{"stage": stage, "dt": dt, "doc": doc, "detail": detail, "qty": qty, "status": status, "customer": customer})
	h = frappe.get_doc("Foundry Heat Register", heat)
	add("Heat", h.doctype, h.name, f"{h.metal_grade} · {h.furnace} · {h.production_date} shift {h.shift or '-'}",
		h.actual_molten_weight, h.status)
	for c in h.charge:
		add("1 Charge", "Batch" if c.batch_no else "Item", c.batch_no or c.item_code,
			f"{c.item_code} ({c.material_type or ''}) from {c.warehouse}", c.weight_kg, c.batch_qc_status)
		if c.batch_no:
			insp = frappe.db.get_value("Batch", c.batch_no, "fdy_rm_inspection")
			if insp:
				add("  RM QC", "Foundry RM Inspection", insp, "Inward inspection of charged batch", None,
					frappe.db.get_value("Foundry RM Inspection", insp, "status"))
	for q in frappe.get_all("Foundry Heat QC", {"heat": heat, "docstatus": 1}, ["name", "attempt_no", "auto_result", "qc_decision", "metal_temperature"], order_by="attempt_no"):
		add("2 Heat QC", "Foundry Heat QC", q.name, f"Attempt {q.attempt_no}: {q.auto_result}, {q.metal_temperature} °C", None, q.qc_decision)
	for t in frappe.get_all("Foundry QTM Test Result", {"heat": heat, "docstatus": 1}, ["name", "test_bar", "result", "retest_of"]):
		add("3 QTM", "Foundry QTM Test Result", t.name, f"Bar {t.test_bar}" + (f" (retest of {t.retest_of})" if t.retest_of else ""), None, t.result)
	for m in frappe.get_all("Foundry Mould Inspection", {"heat": heat, "docstatus": 1}, ["name", "work_order", "result", "moulds_inspected"]):
		add("4 Mould QC", "Foundry Mould Inspection", m.name, f"{m.work_order}", m.moulds_inspected, m.result)
	for p in frappe.db.sql("""select p.name, d.work_order, d.pour_weight, d.moulds_poured, p.result from `tabFoundry Pouring Detail` d
			join `tabFoundry Pouring Entry` p on p.name=d.parent where p.docstatus=1 and p.heat=%s""", heat, as_dict=True):
		add("5 Pouring", "Foundry Pouring Entry", p.name, f"{p.work_order} · {p.moulds_poured} moulds", p.pour_weight, p.result)
	for b in frappe.get_all("Batch", {"fdy_heat": heat, "fdy_work_order": ["is", "set"]},
							["name", "item", "fdy_work_order", "fdy_sales_order", "fdy_marking", "fdy_qc_status"]):
		cust = frappe.db.get_value("Sales Order", b.fdy_sales_order, "customer") if b.fdy_sales_order else None
		add("6 Casting lot", "Batch", b.name, f"{b.item} marking {b.fdy_marking or '-'} · {b.fdy_work_order} · {b.fdy_sales_order or ''}",
			None, b.fdy_qc_status, cust)
		for f in frappe.get_all("Foundry Final QC", {"batch_no": b.name, "docstatus": 1}, ["name", "approved_qty", "decision"]):
			add("7 Final QC", "Foundry Final QC", f.name, b.name, f.approved_qty, f.decision, cust)
		for pk in frappe.db.sql("""select e.name, i.package_no, i.qty from `tabFoundry Packing Item` i join `tabFoundry Packing Entry` e
				on e.name=i.parent where e.docstatus=1 and i.batch_no=%s""", b.name, as_dict=True):
			add("8 Packed", "Foundry Packing Entry", pk.name, f"Package {pk.package_no}", pk.qty, None, cust)
		for dn in frappe.db.sql("""select dn.name, dn.customer, sum(i.qty) q, dn.posting_date from `tabDelivery Note Item` i
				join `tabDelivery Note` dn on dn.name=i.parent where dn.docstatus=1 and i.batch_no=%s group by dn.name""", b.name, as_dict=True):
			add("9 Delivered", "Delivery Note", dn.name, f"{dn.posting_date}", dn.q, "Delivered", dn.customer)
	for n in frappe.get_all("Foundry Non Conformance Report", {"heat": heat}, ["name", "ncr_type", "status", "qty"]):
		add("NCR", "Foundry Non Conformance Report", n.name, n.ncr_type, n.qty, n.status)
	message = None
	if h.mech_test_status == "Failed" or h.heat_qc_status == "Rejected":
		message = f"<div style='color:#b91c1c;font-weight:600'>Heat {heat} has a failed result – every lot and customer above is affected.</div>"
	return cols, rows, message
