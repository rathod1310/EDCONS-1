"""Daily alerts: calibration due, patterns near end of life, pending QC older than a day."""

import frappe
from frappe.utils import add_days, nowdate


def daily_alerts():
	if not frappe.db.exists("DocType", "Foundry Settings"):
		return
	lines = []
	for e in frappe.get_all("Foundry Test Equipment", {"status": "Active", "calibration_due_date": ["<=", add_days(nowdate(), 7)]},
							["name", "calibration_due_date"]):
		lines.append(f"Calibration due: {e.name} on {e.calibration_due_date}")
	for p in frappe.db.sql("""select name, usage_count, max_life_moulds from `tabFoundry Pattern Register`
			where status='Active' and max_life_moulds>0 and usage_count >= 0.9*max_life_moulds""", as_dict=True):
		lines.append(f"Pattern {p.name} at {p.usage_count}/{p.max_life_moulds} moulds")
	pend = frappe.db.count("Foundry RM Inspection", {"docstatus": 0, "creation": ["<", add_days(nowdate(), -1)]})
	if pend:
		lines.append(f"{pend} raw-material inspections pending > 1 day")
	heats = frappe.db.count("Foundry Heat Register", {"status": "Heat QC Pending"})
	if heats:
		lines.append(f"{heats} heats waiting for Heat QC")
	if not lines:
		return
	users = {u for role in ("Foundry Administrator", "Final QC Manager", "Production Supervisor")
			 for u in frappe.get_all("Has Role", {"role": role, "parenttype": "User"}, pluck="parent")}
	for u in users:
		if u in ("Administrator", "Guest"):
			continue
		frappe.get_doc({"doctype": "Notification Log", "for_user": u, "type": "Alert",
						"subject": "Foundry daily alerts", "email_content": "<br>".join(lines)}).insert(ignore_permissions=True)
