# Copyright (c) 2026, EDCons Castings and contributors
"""Foundry Heat Register - one melting batch, one unique Heat Number.

RAW MATERIAL DEDUCTION (no BOM):
  When the operator clicks **Complete Melting**, ONE Repack Stock Entry is posted:
	OUT : every charge row (actual item / batch / warehouse / qty)   e.g. Pig Iron 500 kg, Scrap 300 kg ...
	IN  : Molten Metal - <Grade>, batch = Heat No., qty = actual molten weight (kg)
	+ additional costs: power kWh x rate, coke x rate, furnace hours x rate
  So the molten metal carries the full actual cost of the heat (including melting loss).
  Pouring moves this molten metal batch to Casting WIP, and each Casting Production Entry
  consumes the actual kg poured for its Work Order - this is how one heat's cost is shared
  across several work orders by actual metal used, never equally.
"""

import math

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, flt, now_datetime, time_diff_in_hours

from edcon_foundry.utils.common import (
	batch_qty, ensure_batch, record_override, settings, weight_kg,
)
from edcon_foundry.utils.stock import entry_value, item_rate, make_stock_entry, require_stock

POST_MELT = ("Melting Completed", "Heat QC Pending", "Heat QC Rejected", "Ready for Pouring",
			 "Pouring In Progress", "Pouring Completed", "Closed")


class FoundryHeatRegister(Document):
	# ------------------------------------------------------------ validate
	def validate(self):
		self.validate_lock()
		self.validate_charge()
		self.validate_allocations()
		self.compute()
		if self.status == "Draft" and self.charge:
			self.status = "Charge Prepared"
		if self.status == "Charge Prepared" and not self.charge:
			self.status = "Draft"

	def validate_lock(self):
		if self.is_new():
			return
		before = self.get_doc_before_save()
		if not before or before.status not in POST_MELT:
			return
		sig = lambda d: [(r.item_code, r.batch_no, r.warehouse, flt(r.qty, 3)) for r in d.charge]
		if sig(before) != sig(self) or flt(before.actual_molten_weight) != flt(self.actual_molten_weight):
			frappe.throw(_("Charge and molten weight are locked after Melting Completed (stock already posted). "
						   "Use corrective additions in Heat QC, or cancel the heat via the administrator."))
		if before.metal_grade != self.metal_grade or before.furnace != self.furnace:
			frappe.throw(_("Metal grade / furnace cannot change after melting"))
		if before.status == "Closed":
			changed = [f for f in ("residual_metal_weight", "recorded_metal_loss", "other_accounted_weight")
					   if flt(before.get(f)) != flt(self.get(f))]
			if changed:
				frappe.throw(_("Heat is closed - metal balance is final"))

	def validate_charge(self):
		s = settings()
		grade = frappe.get_cached_doc("Foundry Metal Grade", self.metal_grade)
		allowed_scrap = grade.allowed_scrap_grades()
		approved_wh = {s.wh_rm_store}
		seen = set()
		for r in self.charge:
			key = (r.item_code, r.batch_no, r.warehouse)
			if key in seen:
				frappe.throw(_("Row {0}: duplicate charge line for {1} / {2}").format(r.idx, r.item_code, r.batch_no))
			seen.add(key)
			item = frappe.get_cached_value("Item", r.item_code, ["stock_uom", "has_batch_no", "fdy_material_type",
															   "fdy_inward_qc_required", "fdy_metal_grade"], as_dict=True)
			r.uom = item.stock_uom
			r.material_type = item.fdy_material_type
			if r.warehouse not in approved_wh:
				frappe.throw(_("Row {0}: {1} must be charged from the approved RM Store ({2}). "
							   "Material in QC Hold / Scrap Yard is not approved for melting.")
							 .format(r.idx, r.item_code, s.wh_rm_store))
			if cint(item.has_batch_no) and not r.batch_no:
				frappe.throw(_("Row {0}: select the batch of {1} actually charged").format(r.idx, r.item_code))
			r.batch_qc_status = ""
			if r.batch_no:
				b = frappe.db.get_value("Batch", r.batch_no, ["item", "fdy_qc_status", "fdy_metal_grade",
															   "fdy_reuse_approved"], as_dict=True)
				if b.item != r.item_code:
					frappe.throw(_("Row {0}: batch {1} is not of item {2}").format(r.idx, r.batch_no, r.item_code))
				r.batch_qc_status = b.fdy_qc_status or ""
				if b.fdy_qc_status in ("Rejected", "Blocked", "Hold", "Pending") or (
						cint(item.fdy_inward_qc_required) and b.fdy_qc_status != "Approved"):
					frappe.throw(_("Row {0}: batch {1} is not QC approved ({2}). Unapproved material cannot be melted.")
								 .format(r.idx, r.batch_no, b.fdy_qc_status or "No inspection"))
				if b.fdy_metal_grade:  # internal scrap / returns carry their grade
					if not cint(b.fdy_reuse_approved):
						frappe.throw(_("Row {0}: scrap batch {1} is not approved for reuse").format(r.idx, r.batch_no))
					if b.fdy_metal_grade not in allowed_scrap:
						frappe.throw(_("Row {0}: scrap batch {1} is grade {2} - not compatible with {3}. "
									   "Add it under 'Scrap Compatibility' in the grade only if metallurgy allows.")
									 .format(r.idx, r.batch_no, b.fdy_metal_grade, self.metal_grade))
			if flt(r.qty) <= 0:
				frappe.throw(_("Row {0}: quantity must be positive").format(r.idx))
			r.weight_kg = weight_kg(r.item_code, r.qty)
			if self.status not in POST_MELT:
				r.rate = item_rate(r.item_code, r.warehouse, r.batch_no)
				r.amount = flt(r.rate) * flt(r.qty)

	def validate_allocations(self):
		seen = set()
		for a in self.allocations:
			if a.work_order in seen:
				frappe.throw(_("Work order {0} allocated twice").format(a.work_order))
			seen.add(a.work_order)
			wo = frappe.db.get_value("Foundry Work Order", a.work_order,
									 ["docstatus", "metal_grade", "status"], as_dict=True)
			if wo.docstatus != 1:
				frappe.throw(_("Work order {0} is not released (submitted)").format(a.work_order))
			if wo.metal_grade != self.metal_grade:
				frappe.throw(_("Work order {0} needs grade {1}; this heat is {2}. Grades are never mixed.")
							 .format(a.work_order, wo.metal_grade, self.metal_grade))
			if wo.status in ("Stopped", "Cancelled", "Completed") and not flt(a.actual_pouring_weight):
				frappe.throw(_("Work order {0} is {1}").format(a.work_order, wo.status))

	def compute(self):
		self.total_charge_weight = sum(flt(r.weight_kg) for r in self.charge)
		if self.status not in POST_MELT:
			self.charge_cost = sum(flt(r.amount) for r in self.charge)
		molten = flt(self.actual_molten_weight)
		if molten and self.total_charge_weight:
			if molten > self.total_charge_weight:
				frappe.throw(_("Molten weight ({0} kg) cannot exceed the charged weight ({1} kg)").format(
					molten, self.total_charge_weight))
			self.metal_recovery_pct = molten / self.total_charge_weight * 100
			self.melt_loss_kg = self.total_charge_weight - molten
		total_molten = molten + flt(self.correction_weight)
		if total_molten:
			self.pouring_utilization_pct = flt(self.total_pouring_weight) / total_molten * 100
		self.melting_energy_cost = self.energy_cost()
		furnace_cap = flt(frappe.db.get_value("Foundry Furnace Register", self.furnace, "capacity_kg"))
		if furnace_cap and self.total_charge_weight > furnace_cap * 1.05:
			frappe.msgprint(_("Charge {0} kg exceeds furnace capacity {1} kg").format(
				self.total_charge_weight, furnace_cap), indicator="orange", alert=True)

	def energy_cost(self):
		f = frappe.db.get_value("Foundry Furnace Register", self.furnace,
								["power_rate_per_kwh", "fuel_rate_per_kg", "operating_cost_per_hour"], as_dict=True) or {}
		hours = 0
		if self.melting_start and self.melting_end:
			hours = max(0, time_diff_in_hours(self.melting_end, self.melting_start))
		return (flt(self.power_units_kwh) * flt(f.get("power_rate_per_kwh"))
				+ flt(self.fuel_kg) * flt(f.get("fuel_rate_per_kg"))
				+ hours * flt(f.get("operating_cost_per_hour")))

	# ------------------------------------------------------------ lifecycle
	def after_insert(self):
		self.create_test_bars()

	def create_test_bars(self):
		n = cint(settings().test_bars_per_heat)
		created = cint(self.test_bars_created)
		for i in range(created + 1, n + 1):
			name = f"{self.name}-TB{i}"
			if not frappe.db.exists("Foundry Test Bar Register", name):
				tb = frappe.get_doc({"doctype": "Foundry Test Bar Register", "heat": self.name,
									 "identification": name, "quantity": 1})
				tb.name = name
				tb.flags.name_set = True
				tb.insert(ignore_permissions=True)
		if n > created:
			self.db_set("test_bars_created", n, update_modified=False)
		from edcon_foundry.utils.trace import heat_mech_status
		self.db_set("mech_test_status", heat_mech_status(self.name), update_modified=False)

	def on_trash(self):
		if self.status in POST_MELT:
			frappe.throw(_("A heat with posted stock cannot be deleted"))
		for tb in frappe.get_all("Foundry Test Bar Register", {"heat": self.name}, pluck="name"):
			if frappe.db.exists("Foundry QTM Test Result", {"test_bar": tb}):
				frappe.throw(_("Test results exist for this heat"))
			frappe.delete_doc("Foundry Test Bar Register", tb, ignore_permissions=True)

	# ------------------------------------------------------------ actions
	def _need_role(self, roles):
		frappe.only_for(list(roles) + ["Foundry Administrator"])

	@frappe.whitelist()
	def start_melting(self):
		self._need_role(("Melting Operator", "Furnace Supervisor"))
		if self.status != "Charge Prepared":
			frappe.throw(_("Prepare the charge first (status must be Charge Prepared)"))
		if frappe.db.exists("Foundry Heat Register", {"furnace": self.furnace, "status": "Melting In Progress",
													   "name": ["!=", self.name]}):
			frappe.throw(_("Another heat is already melting in furnace {0}").format(self.furnace))
		self.melting_start = self.melting_start or now_datetime()
		self.status = "Melting In Progress"
		self.save()

	@frappe.whitelist()
	def complete_melting(self):
		"""Posts the raw-material deduction. Idempotent: a second click never consumes twice."""
		self._need_role(("Melting Operator", "Furnace Supervisor"))
		if self.melting_stock_entry:
			frappe.throw(_("Melting already completed ({0})").format(self.melting_stock_entry))
		if self.status not in ("Melting In Progress", "Charge Prepared"):
			frappe.throw(_("Heat must be melting to complete it"))
		if not self.charge:
			frappe.throw(_("Charge table is empty"))
		if flt(self.actual_molten_weight) <= 0:
			frappe.throw(_("Enter the Actual Molten Metal weight (kg) measured / tapped"))
		self.melting_end = self.melting_end or now_datetime()
		self.melting_start = self.melting_start or self.melting_end
		self.validate_charge()
		self.compute()
		for r in self.charge:
			require_stock(r.item_code, r.warehouse, r.qty, r.batch_no, _("Charge row {0}").format(r.idx))

		s = settings()
		molten_item = frappe.get_doc("Foundry Metal Grade", self.metal_grade).ensure_molten_item()
		ensure_batch(molten_item, self.name, fdy_heat=self.name, fdy_metal_grade=self.metal_grade,
					 fdy_qc_status="Pending")
		items = [{"item_code": r.item_code, "qty": r.qty, "s_warehouse": r.warehouse, "batch_no": r.batch_no}
				 for r in self.charge]
		items.append({"item_code": molten_item, "qty": self.actual_molten_weight, "t_warehouse": s.wh_melting,
					  "batch_no": self.name, "is_finished_item": 1})
		add_costs = []
		if s.melting_cost_account and flt(self.melting_energy_cost):
			add_costs.append({"expense_account": s.melting_cost_account, "amount": self.melting_energy_cost,
							  "description": f"Power/fuel/furnace cost - {self.name}"})
		se = make_stock_entry(self, "melting", "Repack", items, posting_date=self.production_date,
							  additional_costs=add_costs, remarks=f"Melting of heat {self.name} ({self.metal_grade})")
		self.melting_stock_entry = se
		self.charge_cost = entry_value(se, outgoing=True)
		self.status = "Heat QC Pending"
		self.heat_qc_status = "Pending"
		self.update_cost()
		self.save()
		frappe.msgprint(_("Raw materials deducted and {0} kg molten metal booked ({1}). Heat QC is now pending.")
						.format(self.actual_molten_weight, se), indicator="green")

	def update_cost(self):
		value = entry_value(self.melting_stock_entry, outgoing=False)
		for se in frappe.get_all("Stock Entry", {"fdy_reference_doctype": "Foundry Heat QC", "docstatus": 1,
												  "fdy_tag": "correction"}, pluck="name"):
			if frappe.db.get_value("Foundry Heat QC", frappe.db.get_value("Stock Entry", se, "fdy_reference_name"),
								   "heat") == self.name:
				value += entry_value(se, outgoing=False)
		self.heat_cost = value
		total = flt(self.actual_molten_weight) + flt(self.correction_weight)
		self.cost_per_kg = value / total if total else 0

	@frappe.whitelist()
	def close_heat(self, residual_metal_weight=None, recorded_metal_loss=None, other_accounted_weight=None,
				   variance_reason=None):
		self._need_role(("Furnace Supervisor",))
		if self.status == "Closed":
			frappe.throw(_("Heat already closed"))
		if self.status not in ("Pouring Completed", "Pouring In Progress", "Heat QC Rejected", "Ready for Pouring"):
			frappe.throw(_("Heat can be closed only after pouring (or after a final QC rejection)"))
		if residual_metal_weight is not None:
			self.residual_metal_weight = flt(residual_metal_weight)
			self.recorded_metal_loss = flt(recorded_metal_loss)
			self.other_accounted_weight = flt(other_accounted_weight)
			self.variance_reason = variance_reason or self.variance_reason
		s = settings()
		molten_item = frappe.db.get_value("Foundry Metal Grade", self.metal_grade, "molten_item")
		balance = batch_qty(self.name, s.wh_melting, molten_item)
		accounted = flt(self.residual_metal_weight) + flt(self.recorded_metal_loss) + flt(self.other_accounted_weight)
		self.unexplained_variance = flt(balance - accounted, 3)
		if self.unexplained_variance < -0.001:
			frappe.throw(_("Accounted weight {0} kg is more than the molten metal still in the furnace ({1} kg). "
						   "Check residual / loss figures.").format(accounted, flt(balance, 3)))
		total = flt(self.actual_molten_weight) + flt(self.correction_weight)
		tol = flt(s.metal_balance_tolerance_pct) / 100 * total
		if self.unexplained_variance > tol:
			# never auto-classify unexplained metal as normal loss
			record_override(self, f"Unexplained metal variance {self.unexplained_variance} kg (tolerance {flt(tol, 2)} kg)",
							self.variance_reason)
		items = []
		if flt(self.residual_metal_weight):
			pig = s.item_furnace_residual
			ensure_batch(pig, f"{self.name}-PIG", fdy_heat=self.name, fdy_metal_grade=self.metal_grade,
						 fdy_reuse_approved=0, fdy_qc_status="Pending")
			make_stock_entry(self, "residual", "Repack", [
				{"item_code": molten_item, "qty": self.residual_metal_weight, "s_warehouse": s.wh_melting,
				 "batch_no": self.name},
				{"item_code": pig, "qty": self.residual_metal_weight, "t_warehouse": s.wh_scrap_yard,
				 "batch_no": f"{self.name}-PIG", "is_finished_item": 1},
			])
		loss = flt(self.recorded_metal_loss) + flt(self.other_accounted_weight) + max(0, self.unexplained_variance)
		if loss > 0.0005:
			items = [{"item_code": molten_item, "qty": loss, "s_warehouse": s.wh_melting, "batch_no": self.name,
					  "expense_account": s.metal_loss_account}]
			make_stock_entry(self, "loss", "Material Issue", items,
							 remarks=f"Metal loss of heat {self.name}: slag/spill {self.recorded_metal_loss} kg, "
									 f"other {self.other_accounted_weight} kg, unexplained {self.unexplained_variance} kg")
		self.close_stock_entry = frappe.db.get_value("Stock Entry", {"fdy_reference_name": self.name,
																	  "fdy_tag": ["in", ["residual", "loss"]],
																	  "docstatus": 1}, "name")
		self.scrap_generated = flt(self.residual_metal_weight)
		self.status = "Closed"
		self.save()

	@frappe.whitelist()
	def refresh_pouring(self):
		refresh_heat_pouring(self.name)


# ------------------------------------------------------------ module functions
def refresh_heat_pouring(heat):
	"""Recompute allocation actuals and pouring totals from submitted pouring / casting entries."""
	doc = frappe.get_doc("Foundry Heat Register", heat)
	rows = frappe.db.sql("""select d.work_order, sum(d.pour_weight), sum(d.moulds_poured), min(p.pouring_start),
			max(ifnull(p.pouring_end, p.pouring_start))
		from `tabFoundry Pouring Detail` d join `tabFoundry Pouring Entry` p on p.name=d.parent
		where p.docstatus=1 and p.heat=%s group by d.work_order""", heat)
	poured = {r[0]: r for r in rows}
	cast = dict(frappe.db.sql("""select work_order, sum(good_qty) from `tabFoundry Casting Production Entry`
		where docstatus=1 and heat=%s group by work_order""", heat))
	existing = {a.work_order for a in doc.allocations}
	for wo in poured:
		if wo not in existing:
			doc.append("allocations", {"work_order": wo})
	starts, ends = [], []
	for a in doc.allocations:
		r = poured.get(a.work_order)
		a.actual_pouring_weight = flt(r[1]) if r else 0
		a.moulds_poured = cint(r[2]) if r else 0
		a.actual_casting_qty = flt(cast.get(a.work_order))
		for k, v in frappe.db.get_value("Foundry Work Order", a.work_order,
										["sales_order", "item_code", "marking", "pattern", "metal_grade"], as_dict=True).items():
			a.set(k, v)
		if r:
			starts.append(r[3])
			ends.append(r[4])
	doc.total_pouring_weight = sum(flt(a.actual_pouring_weight) for a in doc.allocations)
	doc.pouring_start = min(starts) if starts else None
	doc.pouring_end = max(ends) if ends else None
	total = flt(doc.actual_molten_weight) + flt(doc.correction_weight)
	doc.pouring_utilization_pct = doc.total_pouring_weight / total * 100 if total else 0
	if doc.status in ("Ready for Pouring", "Pouring In Progress", "Pouring Completed"):
		last = frappe.db.exists("Foundry Pouring Entry", {"heat": heat, "docstatus": 1, "last_pour_of_heat": 1})
		doc.status = "Pouring Completed" if last else ("Pouring In Progress" if doc.total_pouring_weight else "Ready for Pouring")
	doc.flags.ignore_permissions = True
	doc.flags.ignore_validate_update_after_submit = True
	doc.save()


@frappe.whitelist()
def get_open_work_orders(metal_grade, heat=None):
	"""Released WOs of this grade with metal still to pour - used to auto-fill heat allocation."""
	out = []
	for wo in frappe.get_all("Foundry Work Order",
							 filters={"docstatus": 1, "metal_grade": metal_grade,
									  "status": ["in", ["Not Started", "In Progress"]]},
							 fields=["name", "item_code", "marking", "qty", "cast_good_qty", "pour_weight_per_pc",
									 "pattern", "sales_order", "priority", "target_date", "production_method"],
							 order_by="field(priority,'Urgent','High','Normal'), target_date asc"):
		remaining = max(0, flt(wo.qty) - flt(wo.cast_good_qty))
		if remaining <= 0:
			continue
		wo.remaining_qty = remaining
		wo.metal_required = remaining * flt(wo.pour_weight_per_pc)
		cav = cint(frappe.db.get_value("Foundry Pattern Register", wo.pattern, "cavities")) or 1 if wo.pattern else 1
		wo.moulds_required = math.ceil(remaining / cav)
		out.append(wo)
	return out


@frappe.whitelist()
def get_approved_batches(metal_grade, company=None):
	"""Approved RM + approved compatible scrap batches available in the RM store (for the charge)."""
	s = settings()
	grade = frappe.get_cached_doc("Foundry Metal Grade", metal_grade)
	allowed = grade.allowed_scrap_grades()
	rows = frappe.db.sql("""
		select sle.item_code, coalesce(nullif(sle.batch_no,''), sbe.batch_no) as batch_no,
			sum(ifnull(sbe.qty, sle.actual_qty)) as qty
		from `tabStock Ledger Entry` sle
		left join `tabSerial and Batch Entry` sbe on sbe.parent = sle.serial_and_batch_bundle
		where sle.warehouse=%s and sle.is_cancelled=0
		group by sle.item_code, coalesce(nullif(sle.batch_no,''), sbe.batch_no)
		having qty > 0.0001""", s.wh_rm_store, as_dict=True)
	out = []
	for r in rows:
		item = frappe.get_cached_value("Item", r.item_code, ["item_name", "fdy_material_type", "stock_uom",
															 "fdy_inward_qc_required"], as_dict=True)
		if r.batch_no:
			b = frappe.db.get_value("Batch", r.batch_no, ["fdy_qc_status", "fdy_metal_grade", "fdy_reuse_approved",
														  "expiry_date"], as_dict=True) or {}
			if b.get("fdy_qc_status") in ("Rejected", "Blocked", "Hold", "Pending"):
				continue
			if cint(item.fdy_inward_qc_required) and b.get("fdy_qc_status") != "Approved":
				continue
			if b.get("fdy_metal_grade") and (not cint(b.get("fdy_reuse_approved")) or b.get("fdy_metal_grade") not in allowed):
				continue
		out.append({**r, **item, "warehouse": s.wh_rm_store})
	return out


@frappe.whitelist()
def suggest_charge(heat):
	"""Copy the charge MIX (% by weight) of the last melted heat of the same grade, scale it to the planned
	charge weight and pick approved batches FIFO. The operator then corrects to actual weighed figures."""
	doc = frappe.get_doc("Foundry Heat Register", heat)
	doc.check_permission("write")
	target = flt(doc.planned_charge_weight) or flt(frappe.db.get_value("Foundry Furnace Register", doc.furnace, "capacity_kg"))
	if not target:
		frappe.throw(_("Enter Planned Charge (kg) or furnace capacity"))
	last = frappe.db.get_value("Foundry Heat Register", {"metal_grade": doc.metal_grade, "name": ["!=", heat],
														  "melting_stock_entry": ["is", "set"]}, "name",
							   order_by="production_date desc, creation desc")
	if not last:
		frappe.throw(_("No previous heat of grade {0} to copy the mix from - enter the charge manually.").format(doc.metal_grade))
	mix = {}
	for r in frappe.get_all("Foundry Heat Charge", {"parent": last}, ["item_code", "weight_kg"]):
		mix[r.item_code] = mix.get(r.item_code, 0) + flt(r.weight_kg)
	total = sum(mix.values()) or 1
	avail = {}
	for b in get_approved_batches(doc.metal_grade):
		avail.setdefault(b["item_code"], []).append(b)
	doc.set("charge", [])
	short = []
	for item_code, w in mix.items():
		need_kg = target * w / total
		per_unit = weight_kg(item_code, 1) or 1
		need = need_kg / per_unit
		for b in sorted(avail.get(item_code, []), key=lambda x: x["batch_no"] or ""):
			if need <= 0.0001:
				break
			take = min(need, flt(b["qty"]))
			doc.append("charge", {"item_code": item_code, "batch_no": b["batch_no"], "warehouse": b["warehouse"],
								  "qty": flt(take, 3)})
			need -= take
		if need > 0.01:
			short.append(f"{item_code}: {flt(need * per_unit, 1)} kg")
	doc.save()
	if short:
		frappe.msgprint(_("Not enough approved stock for: {0}").format(", ".join(short)), indicator="orange")
	return doc.name
