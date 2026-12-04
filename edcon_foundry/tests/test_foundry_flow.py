"""End-to-end acceptance test (section 31 of the specification).

	bench --site test_site run-tests --app edcon_foundry

Requires a site with ERPNext and a company set up (chart of accounts, fiscal year)."""

import frappe
from frappe.utils import add_days, flt, now_datetime, nowdate

try:
	from frappe.tests import IntegrationTestCase as TestCase
except ImportError:  # older frappe
	from frappe.tests.utils import FrappeTestCase as TestCase

from edcon_foundry.demo import create_demo_sales_order, setup_demo
from edcon_foundry.utils.common import batch_qty, evaluate_readings


class TestEvaluate(TestCase):
	def test_readings(self):
		rows = [frappe._dict(parameter="C", min_value=3.2, max_value=3.5, mandatory=1, reading=3.3, observation=None),
				frappe._dict(parameter="Si", min_value=1.8, max_value=2.3, mandatory=1, reading=2.6, observation=None)]
		self.assertEqual(evaluate_readings(rows), "Out of Spec")
		rows[1].reading = 2.0
		self.assertEqual(evaluate_readings(rows), "Within Spec")
		rows[1].reading = None
		self.assertEqual(evaluate_readings(rows), "Incomplete")


class TestFoundryFlow(TestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		setup_demo()
		cls.s = frappe.get_single("Foundry Settings")

	def receive(self, item, qty, rate):
		pr = frappe.get_doc({"doctype": "Purchase Receipt", "supplier": "Demo Metals Pvt Ltd", "company": self.s.company,
							 "posting_date": nowdate(), "items": [{"item_code": item, "qty": qty, "rate": rate,
																   "warehouse": self.s.wh_rm_store}]})
		pr.insert()
		self.assertEqual(pr.items[0].warehouse, self.s.wh_rm_qc_hold, "inward RM must be forced to QC Hold")
		pr.submit()
		insp = frappe.get_doc("Foundry RM Inspection", {"purchase_receipt": pr.name})
		return pr, insp

	def approve(self, insp, approved, rejected=0, readings=None):
		for r in insp.readings:
			if readings and r.parameter in readings:
				r.reading = readings[r.parameter]
			elif r.min_value or r.max_value:
				r.reading = (flt(r.min_value) + flt(r.max_value)) / 2 or flt(r.max_value) / 2
			else:
				r.observation = "OK"
		insp.certificate_reference = "MTC-1"
		insp.approved_qty, insp.rejected_qty = approved, rejected
		insp.save()
		insp.submit()
		return insp

	def test_full_flow(self):
		# 1-4 sales order, plan, work orders, patterns
		so = create_demo_sales_order()
		plan = frappe.get_doc({"doctype": "Foundry Production Plan", "company": self.s.company, "customer": "Demo Municipal Corporation"})
		plan.insert()
		plan.get_items()
		self.assertEqual(len(plan.items), 3)
		for r in plan.items:
			if r.marking == "A":
				r.pattern, r.production_method = "PAT-001-CUST", "Machine"
			else:
				r.pattern, r.production_method = "PAT-001-CO", "Manual"
		plan.save()
		plan.submit()
		wos = [frappe.get_doc("Foundry Work Order", r.work_order) for r in plan.items]
		self.assertTrue(all(w.docstatus == 1 for w in wos))
		wo_a = next(w for w in wos if w.marking == "A")

		# 5-7 raw materials + QC, rejected material blocked
		_pr, pig = self.receive("FDY-PIG-IRON", 2000, 48)
		self.approve(pig, 2000, readings={"C": 4.1, "Si": 1.8, "Mn": 0.5, "S": 0.03, "P": 0.1})
		_pr, scrap = self.receive("FDY-STEEL-SCRAP", 1000, 38)
		self.approve(scrap, 800, 200)
		_pr, fesi = self.receive("FDY-FESI", 50, 120)
		self.approve(fesi, 50)
		self.assertEqual(batch_qty(scrap.batch_no, self.s.wh_rm_rejected, "FDY-STEEL-SCRAP"), 200)

		# 8-9 heat with actual charge
		heat = frappe.get_doc({"doctype": "Foundry Heat Register", "company": self.s.company, "furnace": "IF-1",
							   "metal_grade": "Grade 10", "shift": "A", "charge": [
								   {"item_code": "FDY-PIG-IRON", "batch_no": pig.batch_no, "warehouse": self.s.wh_rm_store, "qty": 500},
								   {"item_code": "FDY-STEEL-SCRAP", "batch_no": scrap.batch_no, "warehouse": self.s.wh_rm_store, "qty": 300},
							   ], "allocations": [{"work_order": w.name, "allocated_weight": 32 * 5, "moulds_planned": 5} for w in wos]})
		heat.insert()
		self.assertEqual(frappe.db.count("Foundry Test Bar Register", {"heat": heat.name}), 2)
		# charging rejected scrap from rejected warehouse must fail
		bad = frappe.copy_doc(heat)
		bad.charge[1].warehouse = self.s.wh_rm_rejected
		self.assertRaises(frappe.ValidationError, bad.insert)

		heat.start_melting()
		heat.reload()
		heat.actual_molten_weight = 760
		heat.power_units_kwh = 450
		heat.save()
		heat.complete_melting()
		heat.reload()
		self.assertEqual(heat.status, "Heat QC Pending")
		self.assertTrue(heat.melting_stock_entry)
		self.assertRaises(frappe.ValidationError, heat.complete_melting)  # no double consumption
		self.assertEqual(batch_qty(heat.name, self.s.wh_melting), 760)

		# 11 pouring without QC blocked
		pour = {"doctype": "Foundry Pouring Entry", "heat": heat.name, "result": "Accepted",
				"items": [{"work_order": wo_a.name, "moulds_poured": 5, "pour_weight": 160, "pour_temperature": 1380}]}
		self.assertRaises(frappe.ValidationError, frappe.get_doc(pour).insert)

		# 10/12 heat QC: rejected, then correction + approval (history preserved)
		q1 = frappe.get_doc({"doctype": "Foundry Heat QC", "heat": heat.name, "metal_temperature": 1400,
							 "slag_condition": "Clean", "qc_decision": "Rejected"})
		q1.insert()
		for r in q1.readings:
			r.reading = {"C": 3.3, "Si": 1.6, "Mn": 0.6, "S": 0.08, "P": 0.1}[r.parameter]
		q1.save()
		self.assertEqual(q1.auto_result, "Out of Spec")
		q1.submit()
		q2 = frappe.get_doc({"doctype": "Foundry Heat QC", "heat": heat.name, "metal_temperature": 1400,
							 "slag_condition": "Clean", "qc_decision": "Approved",
							 "corrective_additions": [{"item_code": "FDY-FESI", "batch_no": fesi.batch_no,
													   "warehouse": self.s.wh_rm_store, "qty": 4, "purpose": "raise Si"}]})
		q2.insert()
		for r in q2.readings:
			r.reading = {"C": 3.3, "Si": 2.0, "Mn": 0.6, "S": 0.08, "P": 0.1}[r.parameter]
		q2.save()
		q2.submit()
		heat.reload()
		self.assertEqual(heat.status, "Ready for Pouring")
		self.assertEqual(heat.qc_attempts, 2)

		# 13 mould inspection, 16-17 pouring
		self.assertRaises(frappe.ValidationError, frappe.get_doc(pour).insert)  # no mould approval yet
		for w in wos:
			mi = frappe.get_doc({"doctype": "Foundry Mould Inspection", "heat": heat.name, "work_order": w.name,
								 "moulds_inspected": 5, "result": "Approved"})
			mi.insert()
			for c in mi.checklist:
				c.result = "OK"
			mi.save()
			mi.submit()
		pe = frappe.get_doc({"doctype": "Foundry Pouring Entry", "heat": heat.name, "result": "Accepted", "last_pour_of_heat": 1,
							 "items": [{"work_order": w.name, "moulds_poured": 5, "pour_weight": 160, "pour_temperature": 1380} for w in wos]})
		pe.insert()
		pe.submit()

		# 18-20 shakeout, castings, scrap
		ce = frappe.get_doc({"doctype": "Foundry Casting Production Entry", "heat": heat.name, "pouring_entry": pe.name,
							 "work_order": wo_a.name, "total_castings": 5, "good_qty": 5, "rejected_qty": 0,
							 "runner_riser_weight": 35, "cooling_start": now_datetime(), "cooling_end": now_datetime()})
		ce.insert()
		ce.submit()
		self.assertTrue(ce.batch_no)
		self.assertEqual(batch_qty(ce.batch_no, self.s.wh_casting_wip, "CASTING-001"), 5)
		self.assertGreater(flt(ce.metal_cost), 0)

		# visual after shakeout, then route
		def visual(stage, qty, op=None):
			v = frappe.get_doc({"doctype": "Foundry Visual Inspection", "work_order": wo_a.name, "batch_no": ce.batch_no,
								"stage": stage, "operation": op, "inspected_qty": qty, "passed_qty": qty})
			v.insert()
			v.submit()

		# operation before shakeout visual must be blocked
		op = {"doctype": "Foundry Operation Entry", "work_order": wo_a.name, "batch_no": ce.batch_no,
			  "operation": "Shot Blasting", "input_qty": 5, "accepted_qty": 5}
		self.assertRaises(frappe.ValidationError, frappe.get_doc(op).insert)
		visual("After Shakeout", 5)
		frappe.get_doc(op).insert().submit()
		emp = frappe.db.get_value("Employee", {"status": "Active"}, "name")
		grind = frappe.get_doc({**op, "operation": "Grinding",
								"workers": [{"worker_type": "Employee", "employee": emp, "completed_qty": 5}] if emp else []})
		grind.insert()
		grind.submit()
		self.assertRaises(frappe.ValidationError, frappe.get_doc({**op, "operation": "Painting"}).insert)  # grinding QC pending
		visual("After Operation", 5, "Grinding")
		frappe.get_doc({**op, "operation": "Painting", "inspection_result": "OK"}).insert().submit()
		visual("Final", 5)

		# 14-15 QTM
		tb = frappe.get_all("Foundry Test Bar Register", {"heat": heat.name}, pluck="name")[0]
		qtm = frappe.get_doc({"doctype": "Foundry QTM Test Result", "test_bar": tb, "test_machine": "UTM-40T"})
		qtm.insert()
		for r in qtm.readings:
			r.reading = {"Tensile Strength": 275, "Hardness": 200}[r.parameter]
		qtm.save()
		qtm.submit()
		self.assertEqual(frappe.db.get_value("Foundry Heat Register", heat.name, "mech_test_status"), "Passed")

		# 24 load test – fail, then retest pass
		lt = frappe.get_doc({"doctype": "Foundry Load Test", "work_order": wo_a.name, "batch_no": ce.batch_no,
							 "sample_id": "S1", "test_machine": "Load-Press-600kN", "actual_load_kn": 380, "holding_seconds": 30})
		lt.insert()
		lt.submit()
		self.assertEqual(frappe.db.get_value("Batch", ce.batch_no, "fdy_qc_status"), "Blocked")
		lt2 = frappe.get_doc({"doctype": "Foundry Load Test", "work_order": wo_a.name, "batch_no": ce.batch_no, "retest_of": lt.name,
							  "sample_id": "S2", "test_machine": "Load-Press-600kN", "actual_load_kn": 410, "holding_seconds": 30,
							  "deflection_mm": 0.4})
		lt2.insert()
		lt2.submit()
		self.assertNotEqual(frappe.db.get_value("Batch", ce.batch_no, "fdy_qc_status"), "Blocked")
		for ncr in frappe.get_all("Foundry Non Conformance Report", {"batch_no": ce.batch_no, "docstatus": 0}, pluck="name"):
			n = frappe.get_doc("Foundry Non Conformance Report", ncr)
			n.disposition = "Retest"
			n.save()
			n.submit()

		# 26-27 final QC -> finished goods
		fq = frappe.get_doc({"doctype": "Foundry Final QC", "work_order": wo_a.name, "batch_no": ce.batch_no, "qty_offered": 5,
							 "approved_qty": 5, "rejected_qty": 0, "dimensional_result": "OK", "marking_verified": 1,
							 "quantity_verified": 1})
		fq.insert()
		fq.submit()
		self.assertEqual(batch_qty(ce.batch_no, self.s.wh_finished_goods, "CASTING-001"), 5)

		# 29-30 packing and delivery
		pk = frappe.get_doc({"doctype": "Foundry Packing Entry", "company": self.s.company, "sales_order": so})
		pk.get_items()
		pk.insert()
		pk.submit()
		dn = frappe.get_doc("Delivery Note", pk.make_delivery_note())
		dn.submit()
		wo_a.reload()
		self.assertEqual(wo_a.delivered_qty, 5)
		self.assertGreater(flt(wo_a.actual_cost_per_pc), 0)

		# 31 traceability
		from edcon_foundry.foundry_management.report.foundry_heat_traceability.foundry_heat_traceability import execute
		_cols, rows, *_ = execute({"heat": heat.name})
		self.assertTrue(any(r["stage"] == "9 Delivered" for r in rows))

		# heat close & metal balance
		heat.reload()
		heat.close_heat(residual_metal_weight=280, recorded_metal_loss=4, other_accounted_weight=0)
		heat.reload()
		self.assertEqual(heat.status, "Closed")
		self.assertAlmostEqual(heat.unexplained_variance, 0, places=2)
