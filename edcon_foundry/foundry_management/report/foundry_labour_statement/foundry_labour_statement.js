// Copyright (c) 2026, EDCons Castings and contributors
frappe.query_reports["Foundry Labour Statement"] = {
	filters: [
		{ fieldname: "summary", label: __("Summarise By"), fieldtype: "Select", options: "Worker\nContractor\nOperation\nShift\nDay", default: "Worker" },
		{ fieldname: "detail", label: __("Show Detail Lines"), fieldtype: "Check" },
		{ fieldname: "from_date", label: __("From"), fieldtype: "Date", default: frappe.datetime.month_start() },
		{ fieldname: "to_date", label: __("To"), fieldtype: "Date", default: frappe.datetime.get_today() },
		{ fieldname: "worker_type", label: __("Worker Type"), fieldtype: "Select", options: "\nEmployee\nContractor" },
		{ fieldname: "employee", label: __("Employee"), fieldtype: "Link", options: "Employee" },
		{ fieldname: "contractor", label: __("Contractor"), fieldtype: "Link", options: "Supplier" },
		{ fieldname: "operation", label: __("Operation"), fieldtype: "Link", options: "Foundry Operation Master" },
		{ fieldname: "shift", label: __("Shift"), fieldtype: "Select", options: "\nA\nB\nC\nGeneral" },
		{ fieldname: "payment_status", label: __("Payment"), fieldtype: "Select", options: "\nUnpaid\nPaid" },
	],
};
