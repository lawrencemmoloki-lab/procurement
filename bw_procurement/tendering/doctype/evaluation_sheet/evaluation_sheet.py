import frappe
from frappe.model.document import Document
from frappe.utils import flt

class EvaluationSheet(Document):
    def before_insert(self):
        self.evaluator = frappe.session.user

    def validate(self):
        if not self.evaluator:
            self.evaluator = frappe.session.user

        tender_name = frappe.db.get_value("Tender Evaluation", self.tender_evaluation, "tender")
        if not frappe.db.exists("Bid Opening", {"tender": tender_name, "docstatus": 1}):
            frappe.throw("Cannot evaluate before a submitted Bid Opening exists.")

        is_signed = frappe.db.exists("Evaluation Member", {
            "parent": self.tender_evaluation,
            "user": self.evaluator,
            "declaration_signed": 1,
        })
        if not is_signed:
            frappe.throw("You must be an assigned evaluator with a signed conflict-of-interest declaration.")

        scores = self.get("scores") or []
        if scores:
            tender = frappe.get_doc("Tender", tender_name)
            crit_map = {c.criterion: (flt(c.weight), flt(c.max_mark) or 100.0) for c in (tender.get("criteria") or [])}
            total_weighted = 0.0
            for s in scores:
                if flt(s.mark) < 0 or flt(s.mark) > 100:
                    frappe.throw(f"Mark for {s.criterion} must be between 0 and 100.")
                weight, max_mark = crit_map.get(s.criterion, (0.0, 100.0))
                if flt(s.mark) > max_mark:
                    frappe.throw(f"Mark for {s.criterion} cannot exceed max mark {max_mark}.")
                total_weighted += (flt(s.mark) / max_mark) * weight
            self.weighted_score = round(total_weighted, 2)
            min_tech = flt(tender.get("min_technical_score"))
            if not self.result:
                self.result = "Compliant" if self.weighted_score >= min_tech else "Non-compliant"

        if self.result == "Non-compliant" and not (self.remarks or "").strip():
            frappe.throw("Remarks are mandatory when marking a bid Non-compliant.")

        duplicate = frappe.db.exists("Evaluation Sheet", {
            "tender_evaluation": self.tender_evaluation,
            "bid": self.bid,
            "evaluator": self.evaluator,
            "name": ["!=", self.name],
        })
        if duplicate:
            frappe.throw("You have already submitted an evaluation sheet for this bid.")
