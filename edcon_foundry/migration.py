"""Data migration helpers (CSV -> foundry masters / opening stock).

	bench --site <site> execute edcon_foundry.migration.import_patterns --kwargs "{'path': '/home/frappe/patterns.csv'}"
	bench --site <site> execute edcon_foundry.migration.import_opening_rm --kwargs "{'path': '/home/frappe/opening_rm.csv'}"

CSV headers
  patterns.csv    : pattern_id, pattern_name, item_code, customer, marking, ownership, pattern_type, cavities,
					location, condition, status, usage_count, max_life_moulds
  opening_rm.csv  : item_code, batch_id, qty, rate, metal_grade(optional, for internal scrap)
					Opening RM is received straight into the approved RM Store as already-inspected stock.
Standard masters (Items, Customers, Suppliers, Employees) are best imported with ERPNext Data Import.
"""

import csv

import frappe
from frappe.utils import cint, flt, nowdate

from edcon_foundry.utils.common import ensure_batch, settings
from edcon_foundry.utils.stock import make_stock_entry


def _rows(path):
	with open(path, newline="", encoding="utf-8-sig") as f:
		return [{k.strip(): (v or "").strip() for k, v in r.items()} for r in csv.DictReader(f)]


def import_patterns(path):
	made = 0
	for r in _rows(path):
		if frappe.db.exists("Foundry Pattern Register", r["pattern_id"]):
			continue
		frappe.get_doc({
			"doctype": "Foundry Pattern Register", "pattern_id": r["pattern_id"], "pattern_name": r.get("pattern_name") or r["pattern_id"],
			"item_code": r.get("item_code") or None, "customer": r.get("customer") or None, "marking": r.get("marking") or None,
			"ownership": r.get("ownership") or "Company", "pattern_type": r.get("pattern_type") or "Metal",
			"cavities": cint(r.get("cavities")) or 1, "location": r.get("location"), "condition": r.get("condition") or "Good",
			"status": r.get("status") or "Active", "usage_count": cint(r.get("usage_count")),
			"max_life_moulds": cint(r.get("max_life_moulds")),
		}).insert(ignore_permissions=True)
		made += 1
	frappe.db.commit()
	return f"{made} patterns imported"


class _Ref:
	doctype = "Foundry Settings"

	def __init__(self, name):
		self.name = name

	def get(self, key, default=None):
		return default


def import_opening_rm(path, posting_date=None):
	s = settings()
	items = []
	for r in _rows(path):
		row = {"item_code": r["item_code"], "qty": flt(r["qty"]), "t_warehouse": s.wh_rm_store,
			   "set_basic_rate_manually": 1, "basic_rate": flt(r.get("rate"))}
		if cint(frappe.db.get_value("Item", r["item_code"], "has_batch_no")):
			bid = r.get("batch_id") or f"OPEN-{r['item_code']}"
			ensure_batch(r["item_code"], bid, fdy_qc_status="Approved", fdy_metal_grade=r.get("metal_grade") or None,
						 fdy_reuse_approved=1 if r.get("metal_grade") else 0)
			row["batch_no"] = bid
		items.append(row)
	se = make_stock_entry(_Ref("Foundry Settings"), f"opening-{posting_date or nowdate()}-{frappe.generate_hash(length=6)}",
						  "Material Receipt", items,
						  company=s.company, posting_date=posting_date)
	frappe.db.commit()
	return se
