// Copyright (c) 2026, EDCons Castings and contributors
frappe.query_reports["Foundry Rejection Analysis"] = {
	filters: [
		{ fieldname: "group_by", label: __("Group By"), fieldtype: "Select", options: "defect\ncategory\nheat\noperation\nproduct", default: "defect" },
		{ fieldname: "from_date", label: __("From"), fieldtype: "Date", default: frappe.datetime.add_days(frappe.datetime.get_today(), -30) },
		{ fieldname: "to_date", label: __("To"), fieldtype: "Date", default: frappe.datetime.get_today() },
	],
};
