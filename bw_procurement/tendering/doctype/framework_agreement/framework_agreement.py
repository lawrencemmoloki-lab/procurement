import frappe
from frappe.model.document import Document
from frappe.utils import flt, getdate

class FrameworkAgreement(Document):
    def validate(self):
        if self.valid_from and self.valid_upto and getdate(self.valid_upto) < getdate(self.valid_from):
            frappe.throw("Valid Upto date must be on or after Valid From date.")
        if flt(self.max_value) <= 0:
            frappe.throw("Framework Maximum Value must be greater than zero.")
        if flt(self.min_value) > flt(self.max_value):
            frappe.throw("Minimum Value cannot exceed Maximum Value.")
