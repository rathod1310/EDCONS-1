# Copyright (c) 2026, EDCons Castings and contributors
"""Final QC: the checklist is calculated from product spec + customer requirement; approval moves
the approved pieces Casting WIP -> Finished Goods. Nothing reaches Finished Goods any other way."""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, flt

from edcon_foundry.utils.common import batch_qty, settings
from edcon_foundry.utils.stock import cancel_entries, make_stock_entry
from edcon_foundry.utils.trace import effective_results, recompute_batch_status


class FoundryFinalQC(Document):
	def validate(self):
		from edcon_foundry.foundry_management.doctype.foundry_work_order.foundry_work_order import final_qc_available

		wo = frappe.get_doc("Foundry Work Order", self.work_order)
		if wo.docstatus != 1:
			frappe.throw(_("Work order is not released"))
		if frappe.db.get_value("Batch", self.batch_no, "fdy_work_order") != self.work_order:
			frappe.throw(_("Batch {0} does not belong to {1}").format(self.batch_no, self.work_order))
		self.available_qty = final_qc_available(wo)
		if flt(self.qty_offered) > flt(self.available_qty) + 0.0001:
			frappe.throw(_("Only {0} pcs have completed all operations and QC gates").format(self.available_qty))
		wip = batch_qty(self.batch_no, settings().wh_casting_wip, wo.item_code)
		if flt(self.qty_offered) > wip + 0.0001:
			frappe.throw(_("Batch {0} has only {1} pcs in Casting WIP").format(self.batch_no, wip))
		if flt(self.approved_qty) + flt(self.rejected_qty) != flt(self.qty_offered):
			frappe.throw(_("Approved + Rejected must equal Qty Offered"))
		self.build_checklist(wo)
		if flt(self.approved_qty) and not flt(self.rejected_qty):
			self.decision = "Approved"
		elif flt(self.approved_qty):
			self.decision = "Partially Approved"
		else:
			self.decision = "Rejected"

	@frappe.whitelist()
	def build_checklist(self, wo=None):
		wo = wo or frappe.get_doc("Foundry Work Order", self.work_order)
		heat = frappe.db.get_value("Batch", self.batch_no, "fdy_heat")
		h = frappe.db.get_value("Foundry Heat Register", heat, ["heat_qc_status", "mech_test_status", "latest_heat_qc"],
								as_dict=True) or frappe._dict()
		spec = frappe.get_cached_doc("Foundry Product Specification", wo.product_spec) if wo.product_spec else frappe._dict()
		rows = []

		def add(req, mandatory, status, ref=""):
			rows.append({"requirement": req, "mandatory": 1 if mandatory else 0, "status": status, "reference": ref})

		add("Product & heat traceability", 1, "Complete" if heat else "Failed", f"Heat {heat}" if heat else "No heat on batch")
		add("Heat chemistry approved", 1, "Complete" if h.heat_qc_status == "Approved" else "Failed", h.latest_heat_qc or "")
		# final visual evidence must cover everything approved so far + this lot
		final_passed = flt(frappe.db.sql("""select sum(passed_qty) from `tabFoundry Visual Inspection`
			where docstatus=1 and work_order=%s and stage='Final'""", self.work_order)[0][0])
		need = flt(wo.final_approved_qty) + flt(self.approved_qty)
		add("Final visual inspection", 1, "Complete" if final_passed >= need else "Pending",
			f"{final_passed} passed / {need} needed")
		qtm_req = cint(wo.req_qtm) or cint(frappe.db.get_value("Foundry Metal Grade", wo.metal_grade, "qtm_required"))
		if qtm_req:
			st = {"Passed": "Complete", "Failed": "Failed"}.get(h.mech_test_status, "Pending")
			add("QTM / mechanical test", 1, st, f"Heat QTM: {h.mech_test_status}")
		else:
			add("QTM / mechanical test", 0, "Not Applicable")
		if cint(wo.req_load_test):
			eff = effective_results("Foundry Load Test", {"batch_no": self.batch_no})
			passed = len([t for t in eff if t.result == "Pass"])
			failed = [t.name for t in eff if t.result == "Fail"]
			size = cint(spec.get("load_test_sample_size")) or 1
			st = "Failed" if failed else ("Complete" if passed >= size else "Pending")
			add("Load test", 1, st, f"{passed}/{size} samples passed" + (f"; failed {', '.join(failed)}" if failed else ""))
		else:
			add("Load test", 0, "Not Applicable")
		for flag, label, optype in (("req_heat_treatment", "Heat treatment record", "Heat Treatment"),
									("req_painting", "Painting & paint inspection", "Painting")):
			if cint(wo.get(flag)):
				done = frappe.db.sql("""select sum(e.accepted_qty), group_concat(e.name) from `tabFoundry Operation Entry` e
					where e.docstatus=1 and e.work_order=%s and e.batch_no=%s and e.operation_type=%s
					and ifnull(e.inspection_result,'')!='Not OK'""", (self.work_order, self.batch_no, optype))[0]
				add(label, 1, "Complete" if flt(done[0]) >= flt(self.qty_offered) else "Pending", done[1] or "")
			else:
				add(label, 0, "Not Applicable")
		if cint(wo.req_dimensional):
			add("Dimensional inspection", 1, {"OK": "Complete", "Not OK": "Failed"}.get(self.dimensional_result, "Pending"))
		if wo.marking:
			add(f"Customer marking '{wo.marking}' verified", 1, "Complete" if cint(self.marking_verified) else "Pending")
		add("Quantity verified", 1, "Complete" if cint(self.quantity_verified) else "Pending")
		bstatus = frappe.db.get_value("Batch", self.batch_no, "fdy_qc_status")
		add("Lot not blocked", 1, "Failed" if bstatus in ("Blocked", "Rejected") else "Complete", f"Batch status: {bstatus}")
		open_ncr = frappe.db.get_value("Foundry Non Conformance Report",
									   {"batch_no": self.batch_no, "docstatus": 0, "status": "Open"}, "name")
		add("No open NCR on this lot", 1, "Pending" if open_ncr else "Complete", open_ncr or "")
		if spec.get("customer_inspection"):
			add("Customer inspection requirements", 1, "Complete" if cint(self.packing_ready) else "Pending",
				spec.get("customer_inspection")[:120])
		self.set("checklist", rows)
		return rows

	def before_submit(self):
		if flt(self.approved_qty):
			missing = [r.requirement for r in self.checklist if cint(r.mandatory) and r.status != "Complete"]
			if missing:
				frappe.throw(_("Final QC approval BLOCKED. Incomplete / failed: <br>• {0}").format("<br>• ".join(missing)),
							 title=_("Mandatory checks incomplete"))
		self.inspector = self.inspector or frappe.session.user

	def on_submit(self):
		s = settings()
		item = frappe.db.get_value("Foundry Work Order", self.work_order, "item_code")
		if flt(self.approved_qty):
			se = make_stock_entry(self, "release", "Material Transfer", [
				{"item_code": item, "qty": self.approved_qty, "s_warehouse": s.wh_casting_wip,
				 "t_warehouse": s.wh_finished_goods, "batch_no": self.batch_no}])
			self.db_set("stock_entry", se)
		if flt(self.rejected_qty):
			make_stock_entry(self, "reject", "Material Transfer", [
				{"item_code": item, "qty": self.rejected_qty, "s_warehouse": s.wh_casting_wip,
				 "t_warehouse": s.wh_rejected_castings, "batch_no": self.batch_no}])
			from edcon_foundry.utils.common import make_ncr
			make_ncr(self, "Final QC", _("{0} pcs rejected at Final QC").format(self.rejected_qty), heat=self.heat,
					 work_order=self.work_order, batch_no=self.batch_no, item_code=item, qty=self.rejected_qty)
		recompute_batch_status(self.batch_no)
		self._refresh()

	def before_cancel(self):
		if frappe.db.sql("""select i.name from `tabFoundry Packing Item` i join `tabFoundry Packing Entry` e on e.name=i.parent
				where e.docstatus=1 and i.batch_no=%s limit 1""", self.batch_no):
			frappe.msgprint(_("This batch is already packed - cancelling will fail if the stock has moved"), alert=True)

	def on_cancel(self):
		cancel_entries(self)
		recompute_batch_status(self.batch_no)
		self._refresh()

	def _refresh(self):
		from edcon_foundry.foundry_management.doctype.foundry_work_order.foundry_work_order import update_wo_progress

		update_wo_progress(self.work_order)
