// Copyright (c) 2026, EDCons Castings and contributors
frappe.ui.form.on("Foundry Labour Production Entry", {
	refresh(frm) { edcon_foundry.status_indicator(frm, "payment_status"); },
	operation: fetch_rate, employee: fetch_rate, contractor: fetch_rate, item_code: fetch_rate,
});
function fetch_rate(frm) {
	if (!frm.doc.operation) return;
	frappe.call("edcon_foundry.labour.get_rate_api", { operation: frm.doc.operation, item_code: frm.doc.item_code,
		marking: frm.doc.marking, employee: frm.doc.employee, contractor: frm.doc.contractor, on_date: frm.doc.posting_date })
		.then(r => frm.set_value("rate_per_pc", r.message || 0));
}
