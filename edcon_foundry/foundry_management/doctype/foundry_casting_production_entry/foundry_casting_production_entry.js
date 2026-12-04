// Copyright (c) 2026, EDCons Castings and contributors
frappe.ui.form.on("Foundry Casting Production Entry", {
	setup(frm) {
		frm.set_query("pouring_entry", () => ({ filters: { heat: frm.doc.heat, docstatus: 1 } }));
		frm.set_query("work_order", () => ({ filters: { docstatus: 1 } }));
	},
	pouring_entry(frm) {
		if (!frm.doc.pouring_entry) return;
		frappe.db.get_doc("Foundry Pouring Entry", frm.doc.pouring_entry).then(pe => {
			const wos = [...new Set(pe.items.map(i => i.work_order))];
			frm.set_query("work_order", () => ({ filters: { name: ["in", wos] } }));
			if (wos.length === 1) frm.set_value("work_order", wos[0]);
		});
	},
	good_qty: calc, rejected_qty: calc,
});
function calc(frm) {
	frm.set_value("total_castings", (frm.doc.good_qty || 0) + (frm.doc.rejected_qty || 0));
	if (frm.doc.rejected_qty && frm.doc.casting_weight) frm.set_value("rejected_scrap_weight", frm.doc.rejected_qty * frm.doc.casting_weight);
}
