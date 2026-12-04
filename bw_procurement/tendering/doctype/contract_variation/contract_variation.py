import frappe
from frappe.model.document import Document
from bw_procurement.utils import check_approval_limit

class ContractVariation(Document):
    def validate(self):
        contract = frappe.get_doc("Procurement Contract", self.contract)
        base_value = contract.contract_value or 0
        if base_value <= 0:
            frappe.throw("Base contract value must be greater than zero.")

        prior_sum = frappe.db.sql("""
            SELECT COALESCE(SUM(amount_change), 0)
            FROM `tabContract Variation`
            WHERE contract = %s AND docstatus = 1 AND name != %s
        """, (self.contract, self.name))[0][0] or 0

        new_total_change = prior_sum + (self.amount_change or 0)
        self.cumulative_percent = round((new_total_change / base_value) * 100.0, 2)

        # Reg 104(6), 105(2): Hard stop above 25%
        if self.cumulative_percent > 25.0:
            frappe.throw(f"Cumulative variation ({self.cumulative_percent}%) exceeds the 25% statutory maximum (Reg 104(6), 105(2)).")

        # Reg 121(6): Above 10%, require performance security top-up
        if self.cumulative_percent > 10.0 and not self.performance_security_topup_done:
            frappe.throw("Performance security top-up is required for variations exceeding 10% (Reg 121(6)).")

    def before_submit(self):
        tender = frappe.db.get_value("Procurement Contract", self.contract, "tender")
        org = frappe.db.get_value("Tender", tender, "organization")
        check_approval_limit(org, "Award Tender", abs(self.amount_change or 0))

    def on_submit(self):
        contract = frappe.get_doc("Procurement Contract", self.contract)
        new_value = (contract.contract_value or 0) + (self.amount_change or 0)
        frappe.db.set_value("Procurement Contract", self.contract, "contract_value", new_value)
        if self.new_end_date:
            frappe.db.set_value("Procurement Contract", self.contract, "end_date", self.new_end_date)

        contract.add_comment(
            "Info",
            f"Variation {self.name} ({self.type}) submitted: amount change {self.amount_change or 0}, cumulative {self.cumulative_percent}%."
        )
