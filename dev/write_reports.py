"""Writes script reports. Run: python3 dev/write_reports.py"""
import json
import os

ROOT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "edcon_foundry", "foundry_management", "report")
TS = "2026-12-04 12:00:00.000000"
MGMT = ["Foundry Administrator", "Management Owner", "Production Planner", "Final QC Manager", "Accounts Manager",
		"Production Supervisor", "Furnace Supervisor"]

REPORTS = {}

REPORTS["Foundry Heat Traceability"] = ("Foundry Heat Register", MGMT + ["Heat QC Inspector", "Dispatch Manager"], r'''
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
''', r'''
frappe.query_reports["Foundry Heat Traceability"] = {
	filters: [{ fieldname: "heat", label: __("Heat No."), fieldtype: "Link", options: "Foundry Heat Register", reqd: 1 }],
};
''')

REPORTS["Foundry Melting Performance"] = ("Foundry Heat Register", MGMT, r'''
import frappe
from frappe import _
from frappe.utils import add_days, flt, nowdate


def execute(filters=None):
	f = filters or {}
	cond = ["melting_stock_entry is not null", "production_date between %(from_date)s and %(to_date)s"]
	f.setdefault("from_date", add_days(nowdate(), -30))
	f.setdefault("to_date", nowdate())
	for k in ("metal_grade", "furnace", "shift"):
		if f.get(k):
			cond.append(f"{k}=%({k})s")
	data = frappe.db.sql(f"""select name as heat, production_date, shift, furnace, metal_grade, total_charge_weight,
			actual_molten_weight, correction_weight, metal_recovery_pct, melt_loss_kg, total_pouring_weight,
			pouring_utilization_pct, residual_metal_weight, recorded_metal_loss, unexplained_variance, charge_cost,
			melting_energy_cost, heat_cost, cost_per_kg, power_units_kwh,
			case when actual_molten_weight>0 then power_units_kwh*1000/actual_molten_weight else 0 end as kwh_per_t,
			heat_qc_status, qc_attempts, mech_test_status, status
		from `tabFoundry Heat Register` where {' and '.join(cond)} order by production_date, name""", f, as_dict=True)
	C = lambda l, fn, ft="Float", w=110, o=None: {"label": _(l), "fieldname": fn, "fieldtype": ft, "width": w, **({"options": o} if o else {})}
	cols = [C("Heat", "heat", "Link", 160, "Foundry Heat Register"), C("Date", "production_date", "Date", 95), C("Shift", "shift", "Data", 55),
			C("Furnace", "furnace", "Data", 100), C("Grade", "metal_grade", "Data", 100), C("Charge kg", "total_charge_weight"),
			C("Molten kg", "actual_molten_weight"), C("Additions kg", "correction_weight", w=90), C("Recovery %", "metal_recovery_pct", "Percent", 90),
			C("Melt Loss kg", "melt_loss_kg", w=95), C("Poured kg", "total_pouring_weight"), C("Pour Util %", "pouring_utilization_pct", "Percent", 90),
			C("Residual kg", "residual_metal_weight", w=90), C("Slag/Spill kg", "recorded_metal_loss", w=90),
			C("Unexplained kg", "unexplained_variance", w=100), C("kWh / t", "kwh_per_t", w=80),
			C("Charge Cost", "charge_cost", "Currency"), C("Energy Cost", "melting_energy_cost", "Currency"),
			C("Heat Cost", "heat_cost", "Currency"), C("Cost / kg", "cost_per_kg", "Currency", 90),
			C("Heat QC", "heat_qc_status", "Data", 90), C("QC Attempts", "qc_attempts", "Int", 80),
			C("QTM", "mech_test_status", "Data", 90), C("Status", "status", "Data", 120)]
	chart = {"data": {"labels": [d.heat for d in data], "datasets": [{"name": "Recovery %", "values": [flt(d.metal_recovery_pct, 2) for d in data]}]},
			 "type": "bar", "colors": ["#257de0"]}
	tc = sum(flt(d.total_charge_weight) for d in data)
	tm = sum(flt(d.actual_molten_weight) for d in data)
	summary = [{"label": _("Heats"), "value": len(data), "datatype": "Int"},
			   {"label": _("Charged kg"), "value": tc, "datatype": "Float"},
			   {"label": _("Molten kg"), "value": tm, "datatype": "Float"},
			   {"label": _("Avg Recovery %"), "value": flt(tm / tc * 100, 2) if tc else 0, "datatype": "Percent"}]
	return cols, data, None, chart, summary
''', r'''
frappe.query_reports["Foundry Melting Performance"] = {
	filters: [
		{ fieldname: "from_date", label: __("From"), fieldtype: "Date", default: frappe.datetime.add_days(frappe.datetime.get_today(), -30) },
		{ fieldname: "to_date", label: __("To"), fieldtype: "Date", default: frappe.datetime.get_today() },
		{ fieldname: "metal_grade", label: __("Grade"), fieldtype: "Link", options: "Foundry Metal Grade" },
		{ fieldname: "furnace", label: __("Furnace"), fieldtype: "Link", options: "Foundry Furnace Register" },
		{ fieldname: "shift", label: __("Shift"), fieldtype: "Select", options: "\nA\nB\nC\nGeneral" },
	],
};
''')

REPORTS["Foundry Work Order Profitability"] = ("Foundry Work Order", ["Foundry Administrator", "Management Owner", "Accounts Manager", "Production Planner"], r'''
import frappe
from frappe import _
from frappe.utils import flt


def execute(filters=None):
	f = filters or {}
	cond = ["docstatus=1"]
	for k in ("customer", "item_code", "marking", "work_order", "sales_order", "metal_grade"):
		if f.get(k):
			cond.append(("name" if k == "work_order" else k) + f"=%({k})s")
	if f.get("from_date"):
		cond.append("creation >= %(from_date)s")
	data = frappe.db.sql(f"""select name as work_order, customer, sales_order, item_code, marking, metal_grade, production_method,
			qty, cast_good_qty, final_approved_qty, delivered_qty, selling_rate, estimated_cost_per_pc,
			metal_cost, scrap_credit, labour_cost, consumable_cost, overhead_cost, total_actual_cost, actual_cost_per_pc,
			margin_per_pc, margin_pct, (estimated_cost_per_pc - actual_cost_per_pc) as cost_variance,
			final_approved_qty * selling_rate as revenue, status
		from `tabFoundry Work Order` where {' and '.join(cond)} order by creation desc""", f, as_dict=True)
	group = f.get("group_by")
	if group in ("customer", "marking", "item_code"):
		agg = {}
		for d in data:
			g = agg.setdefault(d.get(group) or "-", {group: d.get(group) or "-", "final_approved_qty": 0, "revenue": 0, "total_actual_cost": 0})
			g["final_approved_qty"] += flt(d.final_approved_qty)
			g["revenue"] += flt(d.revenue)
			g["total_actual_cost"] += flt(d.total_actual_cost)
		data = []
		for g in agg.values():
			g["gross_profit"] = g["revenue"] - g["total_actual_cost"]
			g["margin_pct"] = g["gross_profit"] / g["revenue"] * 100 if g["revenue"] else 0
			data.append(g)
		cols = [{"label": _(frappe.unscrub(group)), "fieldname": group, "fieldtype": "Data", "width": 180},
				{"label": _("Approved Qty"), "fieldname": "final_approved_qty", "fieldtype": "Float", "width": 120},
				{"label": _("Revenue"), "fieldname": "revenue", "fieldtype": "Currency", "width": 140},
				{"label": _("Actual Cost"), "fieldname": "total_actual_cost", "fieldtype": "Currency", "width": 140},
				{"label": _("Gross Profit"), "fieldname": "gross_profit", "fieldtype": "Currency", "width": 140},
				{"label": _("Gross Margin %"), "fieldname": "margin_pct", "fieldtype": "Percent", "width": 120}]
		chart = {"data": {"labels": [d[group] for d in data], "datasets": [{"name": "Gross Margin %", "values": [flt(d["margin_pct"], 1) for d in data]}]},
				 "type": "bar", "colors": ["#257de0"]}
		return cols, data, None, chart
	C = lambda l, fn, ft="Currency", w=110, o=None: {"label": _(l), "fieldname": fn, "fieldtype": ft, "width": w, **({"options": o} if o else {})}
	cols = [C("Work Order", "work_order", "Link", 150, "Foundry Work Order"), C("Customer", "customer", "Link", 150, "Customer"),
			C("Product", "item_code", "Link", 140, "Item"), C("Marking", "marking", "Data", 70), C("Grade", "metal_grade", "Data", 90),
			C("Method", "production_method", "Data", 80), C("Order Qty", "qty", "Float", 80), C("Good Cast", "cast_good_qty", "Float", 80),
			C("Approved", "final_approved_qty", "Float", 80), C("Delivered", "delivered_qty", "Float", 80),
			C("Selling / Pc", "selling_rate"), C("Est. Cost / Pc", "estimated_cost_per_pc"), C("Actual Cost / Pc", "actual_cost_per_pc"),
			C("Cost Variance / Pc", "cost_variance"), C("Margin / Pc", "margin_per_pc"), C("Margin %", "margin_pct", "Percent", 80),
			C("Metal", "metal_cost"), C("Scrap Credit", "scrap_credit"), C("Labour", "labour_cost"), C("Consumables", "consumable_cost"),
			C("Overhead", "overhead_cost"), C("Total Cost", "total_actual_cost"), C("Revenue", "revenue"), C("Status", "status", "Data", 90)]
	return cols, data
''', r'''
frappe.query_reports["Foundry Work Order Profitability"] = {
	filters: [
		{ fieldname: "group_by", label: __("Group By"), fieldtype: "Select", options: "\ncustomer\nmarking\nitem_code" },
		{ fieldname: "customer", label: __("Customer"), fieldtype: "Link", options: "Customer" },
		{ fieldname: "item_code", label: __("Product"), fieldtype: "Link", options: "Item" },
		{ fieldname: "marking", label: __("Marking"), fieldtype: "Select", options: "\nA\nB\nC" },
		{ fieldname: "work_order", label: __("Work Order"), fieldtype: "Link", options: "Foundry Work Order" },
		{ fieldname: "sales_order", label: __("Sales Order"), fieldtype: "Link", options: "Sales Order" },
		{ fieldname: "from_date", label: __("Created From"), fieldtype: "Date" },
	],
};
''')

REPORTS["Foundry Rejection Analysis"] = ("Foundry Visual Inspection", MGMT + ["Visual QC Inspector"], r'''
import frappe
from frappe import _
from frappe.utils import add_days, flt, nowdate


def execute(filters=None):
	f = filters or {}
	f.setdefault("from_date", add_days(nowdate(), -30))
	f.setdefault("to_date", nowdate())
	group = f.get("group_by") or "defect"
	rows = []
	# visual inspection defects
	for r in frappe.db.sql("""select d.defect, dm.defect_name, dm.category, d.qty, d.disposition, v.heat, v.work_order, v.item_code,
			v.marking, ifnull(v.operation, v.stage) as operation, date(v.inspection_datetime) as dt
		from `tabFoundry Defect Detail` d join `tabFoundry Visual Inspection` v on v.name=d.parent
		left join `tabFoundry Defect Master` dm on dm.name=d.defect
		where v.docstatus=1 and date(v.inspection_datetime) between %(from_date)s and %(to_date)s""", f, as_dict=True):
		rows.append(r)
	# operation rejections
	for r in frappe.db.sql("""select e.reject_defect as defect, dm.defect_name, dm.category, e.rejected_qty as qty, 'Reject' as disposition,
			e.heat, e.work_order, e.item_code, e.marking, e.operation, e.posting_date as dt
		from `tabFoundry Operation Entry` e left join `tabFoundry Defect Master` dm on dm.name=e.reject_defect
		where e.docstatus=1 and e.rejected_qty>0 and e.posting_date between %(from_date)s and %(to_date)s""", f, as_dict=True):
		rows.append(r)
	# shakeout rejections
	for r in frappe.db.sql("""select 'SHAKEOUT' as defect, 'Rejected at shakeout' as defect_name, 'Moulding' as category, c.rejected_qty as qty,
			'Scrap' as disposition, c.heat, c.work_order, c.item_code, c.marking, 'Shakeout' as operation, c.posting_date as dt
		from `tabFoundry Casting Production Entry` c where c.docstatus=1 and c.rejected_qty>0
		and c.posting_date between %(from_date)s and %(to_date)s""", f, as_dict=True):
		rows.append(r)
	key = {"defect": "defect_name", "heat": "heat", "operation": "operation", "product": "item_code", "category": "category"}[group]
	agg = {}
	for r in rows:
		k = r.get(key) or "-"
		a = agg.setdefault(k, {"group": k, "qty": 0, "reject": 0, "rework": 0, "heats": set(), "orders": set()})
		a["qty"] += flt(r.qty)
		a["reject" if r.disposition in ("Reject", "Scrap") else "rework"] += flt(r.qty)
		if r.heat:
			a["heats"].add(r.heat)
		if r.work_order:
			a["orders"].add(r.work_order)
	data = sorted(agg.values(), key=lambda x: -x["qty"])
	total = sum(d["qty"] for d in data) or 1
	for d in data:
		d["share"] = d["qty"] / total * 100
		d["heats"] = ", ".join(sorted(d["heats"]))[:200]
		d["orders"] = ", ".join(sorted(d["orders"]))[:200]
	cols = [{"label": _(frappe.unscrub(group)), "fieldname": "group", "fieldtype": "Data", "width": 200},
			{"label": _("Qty"), "fieldname": "qty", "fieldtype": "Float", "width": 90},
			{"label": _("Rejected"), "fieldname": "reject", "fieldtype": "Float", "width": 90},
			{"label": _("Rework/Hold"), "fieldname": "rework", "fieldtype": "Float", "width": 100},
			{"label": _("Share %"), "fieldname": "share", "fieldtype": "Percent", "width": 90},
			{"label": _("Originating Heats"), "fieldname": "heats", "fieldtype": "Data", "width": 260},
			{"label": _("Work Orders"), "fieldname": "orders", "fieldtype": "Data", "width": 260}]
	chart = {"data": {"labels": [d["group"] for d in data[:12]], "datasets": [{"name": "Qty", "values": [d["qty"] for d in data[:12]]}]},
			 "type": "bar", "colors": ["#257de0"]}
	return cols, data, None, chart
''', r'''
frappe.query_reports["Foundry Rejection Analysis"] = {
	filters: [
		{ fieldname: "group_by", label: __("Group By"), fieldtype: "Select", options: "defect\ncategory\nheat\noperation\nproduct", default: "defect" },
		{ fieldname: "from_date", label: __("From"), fieldtype: "Date", default: frappe.datetime.add_days(frappe.datetime.get_today(), -30) },
		{ fieldname: "to_date", label: __("To"), fieldtype: "Date", default: frappe.datetime.get_today() },
	],
};
''')

REPORTS["Foundry Labour Statement"] = ("Foundry Labour Production Entry", ["Foundry Administrator", "Labour Supervisor", "Accounts Manager", "Management Owner", "Grinding Supervisor"], r'''
import frappe
from frappe import _
from frappe.utils import add_days, flt, nowdate


def execute(filters=None):
	f = filters or {}
	f.setdefault("from_date", add_days(nowdate(), -30))
	f.setdefault("to_date", nowdate())
	cond = ["docstatus=1", "posting_date between %(from_date)s and %(to_date)s"]
	for k in ("worker_type", "employee", "contractor", "operation", "shift", "payment_status"):
		if f.get(k):
			cond.append(f"{k}=%({k})s")
	summary = f.get("summary") or "Worker"
	key = {"Worker": "worker_name", "Operation": "operation", "Shift": "shift", "Day": "posting_date", "Contractor": "contractor"}.get(summary)
	if f.get("detail"):
		data = frappe.db.sql(f"""select name, posting_date, shift, worker_name, worker_type, contractor, operation, work_order, item_code,
				marking, heat, completed_qty, accepted_qty, rejected_qty, payable_qty, rate_per_pc, labour_amount, payment_status, labour_payment
			from `tabFoundry Labour Production Entry` where {' and '.join(cond)} order by posting_date, worker_name""", f, as_dict=True)
		C = lambda l, fn, ft="Data", w=110, o=None: {"label": _(l), "fieldname": fn, "fieldtype": ft, "width": w, **({"options": o} if o else {})}
		cols = [C("Entry", "name", "Link", 130, "Foundry Labour Production Entry"), C("Date", "posting_date", "Date", 95), C("Shift", "shift", w=55),
				C("Worker", "worker_name", w=150), C("Type", "worker_type", w=90), C("Operation", "operation", w=120),
				C("Work Order", "work_order", "Link", 140, "Foundry Work Order"), C("Product", "item_code", w=130), C("Marking", "marking", w=70),
				C("Heat", "heat", w=150), C("Completed", "completed_qty", "Float", 90), C("Accepted", "accepted_qty", "Float", 90),
				C("Rejected", "rejected_qty", "Float", 80), C("Payable", "payable_qty", "Float", 80), C("Rate", "rate_per_pc", "Currency", 80),
				C("Amount", "labour_amount", "Currency", 110), C("Payment", "payment_status", w=80),
				C("Paid Via", "labour_payment", "Link", 130, "Foundry Labour Payment")]
		return cols, data
	data = frappe.db.sql(f"""select ifnull({key},'-') as grp, count(*) entries, sum(completed_qty) completed, sum(accepted_qty) accepted,
			sum(rejected_qty) rejected, sum(payable_qty) payable, sum(labour_amount) amount,
			sum(case when payment_status='Paid' then labour_amount else 0 end) paid
		from `tabFoundry Labour Production Entry` where {' and '.join(cond)} group by grp order by amount desc""", f, as_dict=True)
	for d in data:
		d.unpaid = flt(d.amount) - flt(d.paid)
	cols = [{"label": _(summary), "fieldname": "grp", "fieldtype": "Data", "width": 200},
			{"label": _("Entries"), "fieldname": "entries", "fieldtype": "Int", "width": 80},
			{"label": _("Completed"), "fieldname": "completed", "fieldtype": "Float", "width": 100},
			{"label": _("Accepted"), "fieldname": "accepted", "fieldtype": "Float", "width": 100},
			{"label": _("Rejected"), "fieldname": "rejected", "fieldtype": "Float", "width": 90},
			{"label": _("Payable"), "fieldname": "payable", "fieldtype": "Float", "width": 90},
			{"label": _("Amount"), "fieldname": "amount", "fieldtype": "Currency", "width": 120},
			{"label": _("Paid"), "fieldname": "paid", "fieldtype": "Currency", "width": 120},
			{"label": _("Unpaid"), "fieldname": "unpaid", "fieldtype": "Currency", "width": 120}]
	return cols, data
''', r'''
frappe.query_reports["Foundry Labour Statement"] = {
	filters: [
		{ fieldname: "summary", label: __("Summarise By"), fieldtype: "Select", options: "Worker\nContractor\nOperation\nShift\nDay", default: "Worker" },
		{ fieldname: "detail", label: __("Show Detail Lines"), fieldtype: "Check" },
		{ fieldname: "from_date", label: __("From"), fieldtype: "Date", default: frappe.datetime.month_start() },
		{ fieldname: "to_date", label: __("To"), fieldtype: "Date", default: frappe.datetime.get_today() },
		{ fieldname: "worker_type", label: __("Worker Type"), fieldtype: "Select", options: "\nEmployee\nContractor" },
		{ fieldname: "employee", label: __("Employee"), fieldtype: "Link", options: "Employee" },
		{ fieldname: "contractor", label: __("Contractor"), fieldtype: "Link", options: "Supplier" },
		{ fieldname: "operation", label: __("Operation"), fieldtype: "Link", options: "Foundry Operation Master" },
		{ fieldname: "shift", label: __("Shift"), fieldtype: "Select", options: "\nA\nB\nC\nGeneral" },
		{ fieldname: "payment_status", label: __("Payment"), fieldtype: "Select", options: "\nUnpaid\nPaid" },
	],
};
''')

REPORTS["Foundry Production Status"] = ("Foundry Work Order", MGMT + ["Sales Manager", "Dispatch Manager", "Grinding Supervisor"], r'''
import frappe
from frappe import _


def execute(filters=None):
	f = filters or {}
	cond = ["w.docstatus=1"]
	if not f.get("include_completed"):
		cond.append("w.status in ('Not Started','In Progress','Stopped')")
	for k in ("customer", "metal_grade", "production_method", "item_code"):
		if f.get(k):
			cond.append(f"w.{k}=%({k})s")
	data = frappe.db.sql(f"""select w.name, w.customer, w.sales_order, w.item_code, w.marking, w.metal_grade, w.production_method,
			w.pattern, w.target_date, w.priority, w.qty, w.moulds_poured, w.poured_weight, w.cast_good_qty, w.cast_rejected_qty,
			w.shakeout_qc_passed_qty, w.process_rejected_qty, w.final_approved_qty, w.packed_qty, w.delivered_qty, w.pending_qty, w.status,
			(select group_concat(concat(o.operation,': ',o.available_qty) separator ' | ') from `tabFoundry WO Operation` o
				where o.parent=w.name and o.available_qty>0) as waiting_at
		from `tabFoundry Work Order` w where {' and '.join(cond)}
		order by field(w.priority,'Urgent','High','Normal'), w.target_date""", f, as_dict=True)
	C = lambda l, fn, ft="Float", w=90, o=None: {"label": _(l), "fieldname": fn, "fieldtype": ft, "width": w, **({"options": o} if o else {})}
	cols = [C("Work Order", "name", "Link", 140, "Foundry Work Order"), C("Customer", "customer", "Link", 140, "Customer"),
			C("Product", "item_code", "Link", 130, "Item"), C("Marking", "marking", "Data", 65), C("Grade", "metal_grade", "Data", 90),
			C("Method", "production_method", "Data", 75), C("Target", "target_date", "Date", 95), C("Priority", "priority", "Data", 70),
			C("Qty", "qty"), C("Moulds", "moulds_poured", "Int", 70), C("Poured kg", "poured_weight"), C("Good Cast", "cast_good_qty"),
			C("Shakeout Rej", "cast_rejected_qty"), C("Visual OK", "shakeout_qc_passed_qty"), C("Process Rej", "process_rejected_qty"),
			C("Final OK", "final_approved_qty"), C("Packed", "packed_qty"), C("Delivered", "delivered_qty"), C("Balance", "pending_qty"),
			C("Waiting At (pcs)", "waiting_at", "Data", 260), C("Status", "status", "Data", 90)]
	return cols, data
''', r'''
frappe.query_reports["Foundry Production Status"] = {
	filters: [
		{ fieldname: "customer", label: __("Customer"), fieldtype: "Link", options: "Customer" },
		{ fieldname: "item_code", label: __("Product"), fieldtype: "Link", options: "Item" },
		{ fieldname: "metal_grade", label: __("Grade"), fieldtype: "Link", options: "Foundry Metal Grade" },
		{ fieldname: "production_method", label: __("Method"), fieldtype: "Select", options: "\nMachine\nManual" },
		{ fieldname: "include_completed", label: __("Include Completed"), fieldtype: "Check" },
	],
};
''')


def scrub(n):
	return n.lower().replace(" ", "_")


for name, (ref, roles, py, js) in REPORTS.items():
	d = os.path.join(ROOT, scrub(name))
	os.makedirs(d, exist_ok=True)
	open(os.path.join(d, "__init__.py"), "w").close()
	with open(os.path.join(d, scrub(name) + ".py"), "w") as f:
		f.write("# Copyright (c) 2026, EDCons Castings and contributors\n" + py.lstrip())
	with open(os.path.join(d, scrub(name) + ".js"), "w") as f:
		f.write("// Copyright (c) 2026, EDCons Castings and contributors\n" + js.lstrip())
	meta = {"add_total_row": 0, "columns": [], "creation": TS, "disabled": 0, "docstatus": 0, "doctype": "Report",
			"filters": [], "idx": 0, "is_standard": "Yes", "letterhead": None, "modified": TS, "modified_by": "Administrator",
			"module": "Foundry Management", "name": name, "owner": "Administrator", "prepared_report": 0, "ref_doctype": ref,
			"report_name": name, "report_type": "Script Report",
			"roles": [{"role": r} for r in dict.fromkeys(roles + ["System Manager"])]}
	with open(os.path.join(d, scrub(name) + ".json"), "w") as f:
		json.dump(meta, f, indent=1)
open(os.path.join(ROOT, "__init__.py"), "w").close()
print("reports:", len(REPORTS))
