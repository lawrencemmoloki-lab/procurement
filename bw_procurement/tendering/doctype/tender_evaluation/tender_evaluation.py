import frappe
from frappe.model.document import Document

class TenderEvaluation(Document):
    def validate(self):
        tender_org = frappe.db.get_value("Tender", self.tender, "organization")
        policy_name = frappe.db.get_value("Procurement Policy", {"organization": tender_org}, "name")
        min_evals = frappe.db.get_value("Procurement Policy", policy_name, "min_evaluators") if policy_name else 0

        members = self.get("members", [])
        if len(members) < (min_evals or 0):
            frappe.throw(f"At least {min_evals} evaluators are required by policy.")

        users = [m.user for m in members]
        if len(users) != len(set(users)):
            frappe.throw("Duplicate evaluators are not allowed.")
