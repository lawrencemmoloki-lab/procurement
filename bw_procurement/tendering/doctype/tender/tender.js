// Copyright (c) 2026, lawrence mmoloki and contributors
// For license information, please see license.txt

// frappe.ui.form.on("Tender", {
// 	refresh(frm) {

// 	},
// });


frappe.ui.form.on("Tender", {
	refresh(frm) {
		if (frm.doc.status === "Draft" && !frm.is_dirty() && !frm.is_new()) {
			frm.add_custom_button(__("Publish"), () => {
				frm.call("publish").then(() => {
					frm.reload_doc();
					frappe.show_alert({ message: __("Tender Published"), indicator: "green" });
				});
			}).addClass("btn-primary");
		}
	},
});
