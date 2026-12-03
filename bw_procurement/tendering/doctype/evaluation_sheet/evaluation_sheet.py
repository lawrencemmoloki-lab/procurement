import frappe
from frappe.model.document import Document

class EvaluationSheet(Document):
    def before_insert(self):
        self.evaluator = frappe.session.user

    def validate(self):
        if not self.evaluator:
            self.evaluator = frappe.session.user

        tender = frappe.db.get_value("Tender Evaluation", self.tender_evaluation, "tender")
        if not frappe.db.exists("Bid Opening", {"tender": tender, "docstatus": 1}):
            frappe.throw("Cannot evaluate before a submitted Bid Opening exists.")

        is_signed = frappe.db.exists("Evaluation Member", {
            "parent": self.tender_evaluation,
            "user": self.evaluator,
            "declaration_signed": 1
        })
        if not is_signed:
            frappe.throw("You must be an assigned evaluator with a signed conflict-of-interest declaration.")

        if self.result == "Non-compliant" and not (self.remarks or "").strip():
            frappe.throw("Remarks are mandatory when marking a bid Non-compliant.")

        duplicate = frappe.db.exists("Evaluation Sheet", {
            "tender_evaluation": self.tender_evaluation,
            "bid": self.bid,
            "evaluator": self.evaluator,
            "name": ["!=", self.name]
        })
        if duplicate:
            frappe.throw("You have already submitted an evaluation sheet for this bid.")
