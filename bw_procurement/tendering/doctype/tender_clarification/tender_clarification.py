import frappe
from frappe.model.document import Document
from frappe.utils import now_datetime
from bw_procurement.utils import get_bidder_for_user

class TenderClarification(Document):
    def before_insert(self):
        if not (self.bidder and frappe.session.user == "Administrator"):
            bidder = get_bidder_for_user(frappe.session.user)
            if not bidder:
                frappe.throw("Only registered bidders can submit clarifications.")
            self.bidder = bidder

    def validate(self):
        tender = frappe.get_doc("Tender", self.tender)
        if self.is_new():
            if tender.status != "Published" or now_datetime() >= tender.closing_datetime:
                frappe.throw("Clarifications can only be asked while the tender is Published and open.")
        if (self.answer or "").strip() and self.status == "Open":
            self.status = "Answered"
            self.answered_on = now_datetime()
