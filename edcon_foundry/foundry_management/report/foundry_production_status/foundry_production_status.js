// Copyright (c) 2026, EDCons Castings and contributors
frappe.query_reports["Foundry Production Status"] = {
	filters: [
		{ fieldname: "customer", label: __("Customer"), fieldtype: "Link", options: "Customer" },
		{ fieldname: "item_code", label: __("Product"), fieldtype: "Link", options: "Item" },
		{ fieldname: "metal_grade", label: __("Grade"), fieldtype: "Link", options: "Foundry Metal Grade" },
		{ fieldname: "production_method", label: __("Method"), fieldtype: "Select", options: "\nMachine\nManual" },
		{ fieldname: "include_completed", label: __("Include Completed"), fieldtype: "Check" },
	],
};
