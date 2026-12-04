app_name = "edcon_foundry"
app_title = "EDConscastings Foundry Management"
app_publisher = "EDCons Castings"
app_description = "Complete foundry ERP: heats, melting, QC gates, traceability, piece-rate labour and costing on ERPNext 16"
app_email = "admin@edconscastings.com"
app_license = "MIT"
required_apps = ["frappe/erpnext"]

# Desk navigation tile
add_to_apps_screen = [
	{
		"name": "edcon_foundry",
		"logo": "/assets/edcon_foundry/images/foundry.svg",
		"title": "Foundry",
		"route": "/app/foundry",
		"has_permission": "edcon_foundry.api.portal.has_app_permission",
	}
]

app_include_css = "/assets/edcon_foundry/css/foundry.css"
app_include_js = "/assets/edcon_foundry/js/foundry_common.js"

# Extra client scripts for standard ERPNext forms
doctype_js = {
	"Sales Order": "public/js/sales_order.js",
	"Purchase Receipt": "public/js/purchase_receipt.js",
	"Batch": "public/js/batch.js",
}

# Install / migrate
after_install = "edcon_foundry.setup.install.after_install"
after_migrate = "edcon_foundry.setup.install.after_migrate"

# Jinja helpers for print formats (QR codes etc.)
jinja = {
	"methods": [
		"edcon_foundry.utils.qr.get_qr_svg",
		"edcon_foundry.utils.qr.get_qr_data_uri",
		"edcon_foundry.utils.qr.doc_qr",
		"edcon_foundry.utils.qr.scan_url",
	]
}

# Hooks on standard ERPNext documents
doc_events = {
	"Sales Order": {
		"validate": "edcon_foundry.events.sales_order.validate",
		"on_submit": "edcon_foundry.events.sales_order.on_submit",
	},
	"Purchase Receipt": {
		"before_validate": "edcon_foundry.events.purchase_receipt.before_validate",
		"on_submit": "edcon_foundry.events.purchase_receipt.on_submit",
		"on_cancel": "edcon_foundry.events.purchase_receipt.on_cancel",
	},
	"Stock Entry": {
		"validate": "edcon_foundry.events.stock_entry.validate",
	},
	"Delivery Note": {
		"validate": "edcon_foundry.events.delivery_note.validate",
		"on_submit": "edcon_foundry.events.delivery_note.on_submit",
		"on_cancel": "edcon_foundry.events.delivery_note.on_cancel",
	},
}

scheduler_events = {
	"daily": [
		"edcon_foundry.tasks.daily_alerts",
	],
}

# Website: shop-floor portal and management dashboard
website_route_rules = [
	{"from_route": "/foundry/scan/<code>", "to_route": "foundry/scan"},
]

# Global search
global_search_doctypes = {
	"Default": [
		{"doctype": "Foundry Heat Register"},
		{"doctype": "Foundry Work Order"},
		{"doctype": "Foundry Pattern Register"},
		{"doctype": "Foundry Packing Entry"},
	]
}
