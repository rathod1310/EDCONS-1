import frappe
from frappe import _

no_cache = 1


def login_required(path):
	if frappe.session.user == "Guest":
		frappe.local.flags.redirect_location = f"/login?redirect-to={path}"
		raise frappe.Redirect
	from edcon_foundry.api.portal import has_app_permission

	if not has_app_permission():
		frappe.throw(_("You need a Foundry role to open this page"), frappe.PermissionError)


SECTIONS = [
	("1 · Sales & Planning", [
		("Sales Order", "New order with A/B/C markings", "/app/sales-order/new", None),
		("Production Plan", "Pending orders → grade-wise heats → work orders", "/app/foundry-production-plan/new", None),
		("Work Orders", "Open foundry work orders", "/app/foundry-work-order?status=In%20Progress", "wo_open"),
		("Patterns", "Availability, condition, usage", "/app/foundry-pattern-register", None),
	]),
	("2 · Stores & Raw-Material QC", [
		("Purchase Receipt", "Inward goes to QC Hold automatically", "/app/purchase-receipt/new", None),
		("Inward QC Pending", "Approve / reject / partial", "/app/foundry-rm-inspection?docstatus=0", "rm_qc"),
		("Scrap Register", "Record scrap · approve for reuse", "/app/foundry-scrap-recovery-entry/new", None),
	]),
	("3 · Melting & Pouring", [
		("New Heat", "Charge → melt → RM deducted", "/app/foundry-heat-register/new", None),
		("Melting Now", "Charge prepared / melting", "/app/foundry-heat-register?status=Melting%20In%20Progress", "melting"),
		("Heat QC", "Spectro & temperature before pouring", "/app/foundry-heat-register?status=Heat%20QC%20Pending", "heat_qc"),
		("Mould Inspection", "Mandatory before pouring", "/app/foundry-mould-inspection/new", None),
		("Pouring", "Heats ready to pour", "/app/foundry-heat-register?status=Ready%20for%20Pouring", "pouring"),
		("Close Heat", "Residual metal & metal balance", "/app/foundry-heat-register?status=Pouring%20Completed", "to_close"),
	]),
	("4 · Casting & Finishing", [
		("Shakeout / Castings", "Good, rejected, runner-riser kg", "/app/foundry-casting-production-entry/new", None),
		("Operation Entry", "Shot blast · grinding · fettling · HT · paint", "/app/foundry-operation-entry/new", None),
		("Visual Inspection", "Pass / rework / reject with photos", "/app/foundry-visual-inspection/new", None),
		("Sand Recovery", "Reclaim sand, iron particles", "/app/foundry-sand-recovery-entry/new", None),
	]),
	("5 · Testing", [
		("Test Bars", "Pending QTM testing", "/app/foundry-test-bar-register?test_status=Pending", "qtm"),
		("QTM Result", "Tensile / elongation vs grade", "/app/foundry-qtm-test-result/new", None),
		("Load Test", "Proof load for covers / frames", "/app/foundry-load-test/new", None),
		("NCR", "Open non-conformances", "/app/foundry-non-conformance-report?docstatus=0", "ncr"),
	]),
	("6 · Final QC & Dispatch", [
		("Final QC", "Auto checklist → Finished Goods", "/app/foundry-final-qc/new", None),
		("Packing", "Packages with QR labels", "/app/foundry-packing-entry/new", None),
		("Approved Lots", "Ready to pack / dispatch", "/app/batch?fdy_qc_status=Approved", "pack"),
		("Delivery Notes", "Dispatch & invoice", "/app/delivery-note", None),
	]),
	("7 · Labour", [
		("Approve Piece-Rate", "Entries waiting for approval", "/app/foundry-labour-production-entry?docstatus=0", "labour"),
		("Labour Payment", "Payroll / contractor bills", "/app/foundry-labour-payment/new", None),
		("Rates", "Operation / product / worker rates", "/app/foundry-labour-rate-master", None),
	]),
	("8 · Reports", [
		("Management Dashboard", "KPIs & charts", "/foundry/reports", None),
		("Heat Traceability", "Heat → lots → customers", "/app/query-report/Foundry Heat Traceability", None),
		("Melting Performance", "Recovery, loss, cost/kg", "/app/query-report/Foundry Melting Performance", None),
		("Work Order Profitability", "Estimated vs actual cost", "/app/query-report/Foundry Work Order Profitability", None),
		("Rejection Analysis", "Defect · heat · operation", "/app/query-report/Foundry Rejection Analysis", None),
		("Labour Statement", "Worker-wise piece rate", "/app/query-report/Foundry Labour Statement", None),
	]),
]


def get_context(context):
	login_required("/foundry")
	context.no_cache = 1
	context.show_sidebar = 0
	context.title = "EDCons Foundry"
	context.sections = SECTIONS
	context.full_name = frappe.utils.get_fullname(frappe.session.user)
	return context
