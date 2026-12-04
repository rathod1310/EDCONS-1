import frappe
from frappe.sessions import get_csrf_token

from edcon_foundry.www.foundry.index import login_required

no_cache = 1


def get_context(context):
	login_required("/foundry/scan")
	context.no_cache = 1
	context.title = "Scan – EDCons Foundry"
	context.code = frappe.form_dict.get("code") or ""
	context.camera = frappe.form_dict.get("camera") or ""
	context.csrf = get_csrf_token()
	return context
