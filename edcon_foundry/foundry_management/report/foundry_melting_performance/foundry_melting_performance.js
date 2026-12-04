// Copyright (c) 2026, EDCons Castings and contributors
frappe.query_reports["Foundry Melting Performance"] = {
	filters: [
		{ fieldname: "from_date", label: __("From"), fieldtype: "Date", default: frappe.datetime.add_days(frappe.datetime.get_today(), -30) },
		{ fieldname: "to_date", label: __("To"), fieldtype: "Date", default: frappe.datetime.get_today() },
		{ fieldname: "metal_grade", label: __("Grade"), fieldtype: "Link", options: "Foundry Metal Grade" },
		{ fieldname: "furnace", label: __("Furnace"), fieldtype: "Link", options: "Foundry Furnace Register" },
		{ fieldname: "shift", label: __("Shift"), fieldtype: "Select", options: "\nA\nB\nC\nGeneral" },
	],
};
