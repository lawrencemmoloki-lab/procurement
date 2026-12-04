import frappe
from frappe.model.document import Document
from frappe.rate_limiter import rate_limit 

class EndofActivityReport(Document):
    @frappe.whitelist()
    @rate_limit(limit=10, seconds=60)
    def prefill_from_contract(self):
        contract = frappe.get_doc("Procurement Contract", self.contract)
        award = frappe.get_doc("Award Decision", contract.award)
        req_name = frappe.db.get_value("Tender", contract.tender, "requisition")

        self.estimated_cost = frappe.db.get_value("Procurement Requisition", req_name, "estimated_total") if req_name else 0
        self.awarded_amount = award.amount or 0
        self.final_amount = contract.contract_value or 0
        self.start_date = contract.start_date
        self.end_date = contract.end_date

        variations = frappe.get_all(
            "Contract Variation",
            filters={"contract": self.contract, "docstatus": 1},
            fields=["name", "type", "amount_change", "new_end_date"]
        )
        self.variations_summary = "\n".join(
            f"{v.name}: {v.type} ({v.amount_change or 0}, new end: {v.new_end_date or 'N/A'})" for v in variations
        ) or "None"
        return True
