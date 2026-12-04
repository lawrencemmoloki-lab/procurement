// Copyright (c) 2026, lawrence mmoloki and contributors
// For license information, please see license.txt

// frappe.ui.form.on("End of Activity Report", {
// 	refresh(frm) {

// 	},
// });

frappe.ui.form.on("End of Activity Report", {
    prefill_btn(frm) {
        frm.call("prefill_from_contract").then(() => frm.refresh_fields());
    }
});
