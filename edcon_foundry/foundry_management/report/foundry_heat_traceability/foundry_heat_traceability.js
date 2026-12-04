// Copyright (c) 2026, EDCons Castings and contributors
frappe.query_reports["Foundry Heat Traceability"] = {
	filters: [{ fieldname: "heat", label: __("Heat No."), fieldtype: "Link", options: "Foundry Heat Register", reqd: 1 }],
};
