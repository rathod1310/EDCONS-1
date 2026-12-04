# Copyright (c) 2026, EDCons Castings and contributors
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
