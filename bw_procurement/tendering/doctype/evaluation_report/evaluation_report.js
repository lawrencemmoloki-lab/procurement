// Copyright (c) 2026, lawrence mmoloki and contributors
// For license information, please see license.txt

// frappe.ui.form.on("Evaluation Report", {
// 	refresh(frm) {

// 	},
// });

frappe.ui.form.on("Evaluation Report", {
    generate_results(frm) {
        frm.call("generate_results").then(() => frm.refresh_fields());
    }
});
