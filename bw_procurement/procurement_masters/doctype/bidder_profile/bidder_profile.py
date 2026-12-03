import frappe
from frappe.model.document import Document

class BidderProfile(Document):
    def before_insert(self):
        self.status = "Pending"
        self.append("users", {"user": frappe.session.user})

    def after_insert(self):
        user_doc = frappe.get_doc("User", frappe.session.user)
        user_doc.add_roles("Bidder")

    def validate(self):
        if not self.is_new() and self.has_value_changed("status"):
            if "System Manager" not in frappe.get_roles():
                frappe.throw("Only a System Manager can change the profile status.")
