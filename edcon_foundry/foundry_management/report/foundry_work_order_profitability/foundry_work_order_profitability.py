# Copyright (c) 2026, EDCons Castings and contributors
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
