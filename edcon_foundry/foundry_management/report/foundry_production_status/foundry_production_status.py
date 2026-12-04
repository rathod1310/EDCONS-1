# Copyright (c) 2026, EDCons Castings and contributors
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
