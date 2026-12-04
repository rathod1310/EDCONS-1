# Copyright (c) 2026, EDCons Castings and contributors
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
