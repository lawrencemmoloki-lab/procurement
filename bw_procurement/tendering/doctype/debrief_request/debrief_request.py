import frappe
from frappe.model.document import Document
from bw_procurement.utils import get_bidder_for_user

class DebriefRequest(Document):
    def before_insert(self):
        bidder = get_bidder_for_user(frappe.session.user)
        if not bidder:
            frappe.throw("You must have a Bidder Profile to request a debrief.")
        self.bidder = bidder
        if self.bid and not self.tender:
            self.tender = frappe.db.get_value("Bid", self.bid, "tender")

    def validate(self):
        if not self.bidder:
            self.bidder = get_bidder_for_user(frappe.session.user)
        if not self.tender and self.bid:
            self.tender = frappe.db.get_value("Bid", self.bid, "tender")

        bid_info = frappe.db.get_value("Bid", self.bid, ["bidder", "tender"], as_dict=True)
        if not bid_info or bid_info.bidder != self.bidder or bid_info.tender != self.tender:
            frappe.throw("You can only request a debrief for your own bid on this tender.")

        if not frappe.db.exists("Award Decision", {"tender": self.tender, "docstatus": 1}):
            frappe.throw("Debrief requests are only allowed after the Award Decision is submitted.")

        if frappe.db.exists("Debrief Request", {"bid": self.bid, "name": ["!=", self.name]}):
            frappe.throw("A debrief request already exists for this bid.")
