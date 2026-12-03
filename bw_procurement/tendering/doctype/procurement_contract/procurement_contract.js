// Copyright (c) 2026, lawrence mmoloki and contributors
// For license information, please see license.txt

// frappe.ui.form.on("Procurement Contract", {
// 	refresh(frm) {

// 	},
// });
frappe.ui.form.on("Procurement Contract", {
    create_po(frm) {
        frm.call("create_purchase_order").then((r) => {
            if (r.message) {
                frappe.msgprint(`Purchase Order ${r.message} created.`);
                frm.reload_doc();
            }
        });
    }
});
