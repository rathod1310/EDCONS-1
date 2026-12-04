# Copyright (c) 2026, EDCons Castings and contributors
"""Monthly / weekly piece-rate settlement.

Employees  -> HRMS Additional Salary (flows into the normal salary slip)
Contractors -> draft Purchase Invoice per contractor (Accounts posts and pays)
Every labour entry can be paid only once (status + link + DB check on submit)."""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from edcon_foundry.utils.common import settings


class FoundryLabourPayment(Document):
	def validate(self):
		seen = set()
		for r in self.entries:
			if r.labour_entry in seen:
				frappe.throw(_("Labour entry {0} listed twice").format(r.labour_entry))
			seen.add(r.labour_entry)
			le = frappe.db.get_value("Foundry Labour Production Entry", r.labour_entry,
									 ["docstatus", "payment_status", "worker_type", "worker_name", "employee",
									  "contractor", "operation", "payable_qty", "labour_amount"], as_dict=True)
			if le.docstatus != 1:
				frappe.throw(_("Labour entry {0} is not approved").format(r.labour_entry))
			if le.payment_status == "Paid":
				frappe.throw(_("Labour entry {0} is already paid").format(r.labour_entry))
			if le.worker_type != self.worker_type:
				frappe.throw(_("Labour entry {0} is for a {1}").format(r.labour_entry, le.worker_type))
			r.worker, r.employee, r.contractor = le.worker_name, le.employee, le.contractor
			r.operation, r.qty, r.amount = le.operation, le.payable_qty, le.labour_amount
		self.total_amount = sum(flt(r.amount) for r in self.entries)

	@frappe.whitelist()
	def get_entries(self):
		filters = {"docstatus": 1, "payment_status": "Unpaid", "worker_type": self.worker_type,
				   "posting_date": ["between", [self.from_date, self.to_date]]}
		if self.company:
			filters["company"] = self.company
		if self.worker_type == "Contractor" and self.contractor:
			filters["contractor"] = self.contractor
		in_drafts = set(frappe.db.sql_list("""select i.labour_entry from `tabFoundry Labour Payment Item` i
			join `tabFoundry Labour Payment` p on p.name=i.parent where p.docstatus=0 and p.name!=%s""", self.name or ""))
		self.set("entries", [])
		for le in frappe.get_all("Foundry Labour Production Entry", filters=filters, pluck="name",
								 order_by="posting_date asc"):
			if le not in in_drafts:
				self.append("entries", {"labour_entry": le})
		self.validate()
		return len(self.entries)

	def on_submit(self):
		created = []
		groups = {}
		for r in self.entries:
			key = r.employee if self.worker_type == "Employee" else r.contractor
			groups.setdefault(key, 0)
			groups[key] += flt(r.amount)
		s = settings()
		if self.worker_type == "Employee":
			if not frappe.db.exists("DocType", "Additional Salary"):
				frappe.throw(_("HRMS app is not installed - install HRMS to post piece-rate earnings to payroll"))
			comp = s.labour_salary_component or "Piece Rate Earnings"
			if not frappe.db.exists("Salary Component", comp):
				frappe.get_doc({"doctype": "Salary Component", "salary_component": comp,
								"salary_component_abbr": "PRE", "type": "Earning"}).insert(ignore_permissions=True)
			for emp, amt in groups.items():
				if amt <= 0:
					continue
				ad = frappe.get_doc({
					"doctype": "Additional Salary", "employee": emp, "company": self.company,
					"salary_component": comp, "amount": amt, "payroll_date": self.posting_date,
					"overwrite_salary_structure_amount": 0, "ref_doctype": self.doctype, "ref_docname": self.name,
				})
				ad.insert(ignore_permissions=True)
				ad.submit()
				created.append(f"Additional Salary {ad.name}")
		else:
			item = s.contractor_service_item
			if not item:
				frappe.throw(_("Set Contractor Service Item in Foundry Settings"))
			for sup, amt in groups.items():
				if amt <= 0:
					continue
				pi = frappe.get_doc({
					"doctype": "Purchase Invoice", "supplier": sup, "company": self.company,
					"posting_date": self.posting_date, "bill_date": self.posting_date,
					"remarks": f"Piece-rate labour {self.from_date} to {self.to_date} ({self.name})",
					"items": [{"item_code": item, "qty": 1, "rate": amt,
							   "expense_account": s.contractor_expense_account or None,
							   "cost_center": s.cost_center or None}],
				})
				pi.insert(ignore_permissions=True)  # draft: Accounts verifies TDS / GST and submits
				created.append(f"Purchase Invoice {pi.name}")
		for r in self.entries:
			# guard against a parallel payment of the same entry
			updated = frappe.db.sql("""update `tabFoundry Labour Production Entry`
				set payment_status='Paid', labour_payment=%s where name=%s and payment_status='Unpaid'""",
									(self.name, r.labour_entry))
			if not frappe.db.get_value("Foundry Labour Production Entry", r.labour_entry, "labour_payment") == self.name:
				frappe.throw(_("Labour entry {0} was paid by another document").format(r.labour_entry))
		self.db_set("created_documents", "\n".join(created))

	def on_cancel(self):
		for line in (self.created_documents or "").splitlines():
			dt, _sp, name = line.rpartition(" ")
			if not frappe.db.exists(dt, name):
				continue
			doc = frappe.get_doc(dt, name)
			if doc.docstatus == 1:
				doc.flags.ignore_permissions = True
				doc.cancel()
			elif doc.docstatus == 0:
				frappe.delete_doc(dt, name, ignore_permissions=True)
		for r in self.entries:
			frappe.db.set_value("Foundry Labour Production Entry", r.labour_entry,
								{"payment_status": "Unpaid", "labour_payment": None}, update_modified=False)
