// Copyright (c) 2026, lawrence mmoloki and contributors
// For license information, please see license.txt

// frappe.ui.form.on("Organization", {
// 	refresh(frm) {

// 	},
// });
frappe.ui.form.on("Organization", {
    refresh(frm) {
        if (!frm.is_new() && frm.doc.status === "Pending approval" && frappe.user.has_role("System Manager")) {
            frm.add_custom_button(__("Approve Organization"), () => {
                frm.call("approve").then(() => frm.reload_doc());
            });
        }
    },
    invite_user_btn(frm) {
        frappe.prompt([
            {fieldname: "email", label: "Email", fieldtype: "Data", reqd: 1},
            {fieldname: "full_name", label: "Full Name", fieldtype: "Data", reqd: 1},
            {fieldname: "role", label: "Role", fieldtype: "Select", options: "Organization Admin\nProcurement Officer\nEvaluator\nFinance Officer\nAccounting Officer", reqd: 1}
        ], (vals) => {
            frm.call("invite_user", vals).then(() => frm.reload_doc());
        }, __("Invite Organization Member"));
    }
});
