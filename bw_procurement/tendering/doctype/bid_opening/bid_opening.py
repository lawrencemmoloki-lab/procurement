import frappe
from frappe.model.document import Document
from frappe.utils import now_datetime

class BidOpening(Document):
    def validate(self):
        tender = frappe.get_doc("Tender", self.tender)
        if now_datetime() < tender.closing_datetime:
            frappe.throw("Cannot open bids before the tender closing date and time.")

        policy_name = frappe.db.get_value("Procurement Policy", {"organization": tender.organization}, "name")
        min_witnesses = frappe.db.get_value("Procurement Policy", policy_name, "min_opening_witnesses") if policy_name else 0
        
        if len(self.get("witnesses", [])) < (min_witnesses or 0):
            frappe.throw(f"At least {min_witnesses} witnesses are required by policy.")

    def before_submit(self):
        self.opened_on = now_datetime()
        self.opened_by = frappe.session.user
        self.set("bids", [])

        submitted_bids = frappe.get_all(
            "Bid",
            filters={"tender": self.tender, "status": "Submitted"},
            fields=["name", "bidder", "bid_amount"]
        )

        for b in submitted_bids:
            self.append("bids", {
                "bid": b.name,
                "bidder": b.bidder,
                "amount": b.bid_amount
            })

    def on_submit(self):
        for row in self.get("bids", []):
            frappe.db.set_value("Bid", row.bid, "status", "Opened")
        frappe.db.set_value("Tender", self.tender, "status", "Closed")

    def before_cancel(self):
        frappe.throw("Bid Openings cannot be cancelled once submitted.")
