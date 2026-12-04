# Copyright (c) 2026, EDCons Castings and contributors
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
