import frappe
from frappe.model.document import Document
from frappe.utils import add_days, flt, today

class PaymentCertificate(Document):
    def validate(self):
        if not (self.deliverable or "").strip():
            frappe.throw("Interim payments must link to a verifiable deliverable (Reg 111).")
        if flt(self.amount) <= 0:
            frappe.throw("Certified amount must be greater than zero.")
        if flt(self.deliverable_value) > 0 and flt(self.amount) > flt(self.deliverable_value):
            frappe.throw("Certified amount cannot exceed the deliverable value (Reg 111).")

        contract_val = flt(frappe.db.get_value("Procurement Contract", self.contract, "contract_value"))
        prior_paid = frappe.db.sql(
            """SELECT COALESCE(SUM(amount), 0) FROM `tabPayment Certificate`
               WHERE contract = %s AND docstatus = 1 AND name != %s""",
            (self.contract, self.name or ""),
        )[0][0]
        if contract_val > 0 and (flt(prior_paid) + flt(self.amount)) > contract_val:
            frappe.throw("Cumulative certified payments cannot exceed the total contract value.")

        cert_date = self.certified_on or today()
        self.due_date = add_days(cert_date, 30)
