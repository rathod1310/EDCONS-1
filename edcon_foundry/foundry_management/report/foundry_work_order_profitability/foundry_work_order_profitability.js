// Copyright (c) 2026, EDCons Castings and contributors
frappe.query_reports["Foundry Work Order Profitability"] = {
	filters: [
		{ fieldname: "group_by", label: __("Group By"), fieldtype: "Select", options: "\ncustomer\nmarking\nitem_code" },
		{ fieldname: "customer", label: __("Customer"), fieldtype: "Link", options: "Customer" },
		{ fieldname: "item_code", label: __("Product"), fieldtype: "Link", options: "Item" },
		{ fieldname: "marking", label: __("Marking"), fieldtype: "Select", options: "\nA\nB\nC" },
		{ fieldname: "work_order", label: __("Work Order"), fieldtype: "Link", options: "Foundry Work Order" },
		{ fieldname: "sales_order", label: __("Sales Order"), fieldtype: "Link", options: "Sales Order" },
		{ fieldname: "from_date", label: __("Created From"), fieldtype: "Date" },
	],
};
