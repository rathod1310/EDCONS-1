"""Data for the management web dashboard (/foundry/reports) and desk dashboards."""

import frappe
from frappe import _
from frappe.utils import add_days, flt, getdate, nowdate

MGMT_ROLES = {"Management Owner", "Foundry Administrator", "Accounts Manager", "Production Planner",
			  "Final QC Manager", "System Manager", "Production Supervisor"}


def _check():
	if frappe.session.user == "Guest":
		frappe.throw(_("Please log in"), frappe.PermissionError)
	if frappe.session.user != "Administrator" and not (MGMT_ROLES & set(frappe.get_roles())):
		frappe.throw(_("Dashboard is for management / supervisors"), frappe.PermissionError)


def _v(sql, params=None):
	r = frappe.db.sql(sql, params or {})
	return flt(r[0][0]) if r and r[0][0] is not None else 0


@frappe.whitelist()
def get_dashboard(from_date=None, to_date=None):
	_check()
	to_date = getdate(to_date or nowdate())
	from_date = getdate(from_date or add_days(to_date, -30))
	p = {"f": from_date, "t": to_date, "today": nowdate()}
	show_money = bool({"Management Owner", "Accounts Manager", "Foundry Administrator", "System Manager"}
					  & set(frappe.get_roles())) or frappe.session.user == "Administrator"

	charge = _v("select sum(total_charge_weight) from `tabFoundry Heat Register` where melting_stock_entry is not null and production_date between %(f)s and %(t)s", p)
	molten = _v("select sum(actual_molten_weight) from `tabFoundry Heat Register` where melting_stock_entry is not null and production_date between %(f)s and %(t)s", p)
	poured = _v("select sum(d.pour_weight) from `tabFoundry Pouring Detail` d join `tabFoundry Pouring Entry` e on e.name=d.parent where e.docstatus=1 and e.posting_date between %(f)s and %(t)s", p)
	cast = frappe.db.sql("""select sum(good_qty), sum(rejected_qty), sum(good_qty*casting_weight), sum(runner_riser_weight),
		sum(rejected_scrap_weight), sum(metal_cost), sum(scrap_value)
		from `tabFoundry Casting Production Entry` where docstatus=1 and posting_date between %(f)s and %(t)s""", p)[0]
	good, rej_cast, good_kg = flt(cast[0]), flt(cast[1]), flt(cast[2])
	proc_rej = _v("select sum(rejected_qty) from `tabFoundry Operation Entry` where docstatus=1 and posting_date between %(f)s and %(t)s", p)
	vis_rej = _v("select sum(rejected_qty) from `tabFoundry Visual Inspection` where docstatus=1 and date(inspection_datetime) between %(f)s and %(t)s", p)
	fqc_rej = _v("select sum(rejected_qty) from `tabFoundry Final QC` where docstatus=1 and posting_date between %(f)s and %(t)s", p)
	residual = _v("select sum(residual_metal_weight) from `tabFoundry Heat Register` where status='Closed' and production_date between %(f)s and %(t)s", p)
	labour = _v("select sum(labour_amount) from `tabFoundry Labour Production Entry` where docstatus=1 and posting_date between %(f)s and %(t)s", p)
	consum = _v("select sum(consumable_cost) from `tabFoundry Operation Entry` where docstatus=1 and posting_date between %(f)s and %(t)s", p)
	total_rej = rej_cast + proc_rej + vis_rej + fqc_rej

	kpis = [
		{"label": "Sales Orders Today", "value": _v("select count(*) from `tabSales Order` where docstatus=1 and transaction_date=%(today)s", p)},
		{"label": "Pending Production (pcs)", "value": _v("select sum(pending_qty) from `tabFoundry Work Order` where docstatus=1 and status in ('Not Started','In Progress')")},
		{"label": "Melted (kg)", "value": molten},
		{"label": "Metal Recovery %", "value": flt(molten / charge * 100, 2) if charge else 0, "suffix": "%"},
		{"label": "Poured (kg)", "value": poured},
		{"label": "Casting Yield %", "value": flt(good_kg / poured * 100, 2) if poured else 0, "suffix": "%"},
		{"label": "Good Castings (pcs)", "value": good},
		{"label": "Rejection %", "value": flt(total_rej / (good + rej_cast) * 100, 2) if (good + rej_cast) else 0, "suffix": "%"},
		{"label": "Scrap Generated (kg)", "value": flt(cast[3]) + flt(cast[4]) + residual},
		{"label": "Pending Deliveries (pcs)", "value": _v("""select sum(soi.qty - soi.delivered_qty) from `tabSales Order Item` soi
			join `tabSales Order` so on so.name=soi.parent where so.docstatus=1 and so.status not in ('Closed','Completed')
			and soi.fdy_product_spec is not null""")},
	]
	if show_money:
		kpis += [
			{"label": "Metal Cost", "value": flt(cast[5]) - flt(cast[6]), "money": 1},
			{"label": "Labour Cost", "value": labour, "money": 1},
			{"label": "Production Cost", "value": flt(cast[5]) - flt(cast[6]) + labour + consum, "money": 1},
		]

	melt_trend = frappe.db.sql("""select production_date, sum(actual_molten_weight), sum(total_charge_weight)
		from `tabFoundry Heat Register` where melting_stock_entry is not null and production_date between %(f)s and %(t)s
		group by production_date order by production_date""", p)
	defects = frappe.db.sql("""select dm.defect_name, sum(d.qty) q from `tabFoundry Defect Detail` d
		join `tabFoundry Visual Inspection` v on v.name=d.parent join `tabFoundry Defect Master` dm on dm.name=d.defect
		where v.docstatus=1 and date(v.inspection_datetime) between %(f)s and %(t)s group by dm.defect_name order by q desc limit 10""", p)
	heats = frappe.db.sql("""select name, metal_recovery_pct, pouring_utilization_pct, heat_qc_status, mech_test_status, metal_grade
		from `tabFoundry Heat Register` where melting_stock_entry is not null and production_date between %(f)s and %(t)s
		order by production_date desc, name desc limit 20""", p, as_dict=True)
	method = frappe.db.sql("""select w.production_method, sum(c.good_qty) from `tabFoundry Casting Production Entry` c
		join `tabFoundry Work Order` w on w.name=c.work_order where c.docstatus=1 and c.posting_date between %(f)s and %(t)s
		group by w.production_method""", p)
	qc = {
		"Raw Material QC": frappe.db.count("Foundry RM Inspection", {"docstatus": 0}),
		"Heat QC": frappe.db.count("Foundry Heat Register", {"status": ["in", ["Heat QC Pending", "Heat QC Rejected"]]}),
		"Mould Inspection (draft)": frappe.db.count("Foundry Mould Inspection", {"docstatus": 0}),
		"QTM Testing": frappe.db.count("Foundry Test Bar Register", {"test_status": ["in", ["Pending", "Retest"]]}),
		"Load Test (draft)": frappe.db.count("Foundry Load Test", {"docstatus": 0}),
		"Visual Inspection (draft)": frappe.db.count("Foundry Visual Inspection", {"docstatus": 0}),
		"Final QC (draft)": frappe.db.count("Foundry Final QC", {"docstatus": 0}),
		"Open NCR": frappe.db.count("Foundry Non Conformance Report", {"docstatus": 0}),
	}
	out = {
		"from_date": str(from_date), "to_date": str(to_date), "kpis": kpis, "qc_pending": qc,
		"melt_trend": {"labels": [str(r[0]) for r in melt_trend], "molten": [flt(r[1]) for r in melt_trend],
					   "charge": [flt(r[2]) for r in melt_trend]},
		"defects": {"labels": [r[0] for r in defects], "values": [flt(r[1]) for r in defects]},
		"method": {"labels": [r[0] or "-" for r in method], "values": [flt(r[1]) for r in method]},
		"heats": heats, "show_money": show_money,
	}
	if show_money:
		cust = frappe.db.sql("""select customer, sum(final_approved_qty*selling_rate) rev, sum(total_actual_cost) cost
			from `tabFoundry Work Order` where docstatus=1 and final_approved_qty>0 group by customer order by rev desc limit 10""")
		mark = frappe.db.sql("""select ifnull(marking,'-'), sum(final_approved_qty*selling_rate), sum(total_actual_cost)
			from `tabFoundry Work Order` where docstatus=1 and final_approved_qty>0 group by marking""")
		out["customers"] = {"labels": [r[0] or "-" for r in cust], "revenue": [flt(r[1]) for r in cust],
							"cost": [flt(r[2]) for r in cust],
							"margin_pct": [flt((r[1] - r[2]) / r[1] * 100, 1) if flt(r[1]) else 0 for r in cust]}
		out["markings"] = {"labels": [r[0] for r in mark],
						   "margin_pct": [flt((r[1] - r[2]) / r[1] * 100, 1) if flt(r[1]) else 0 for r in mark]}
	return out
