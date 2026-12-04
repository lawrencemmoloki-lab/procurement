import frappe
from frappe.model.document import Document
from frappe.utils import now_datetime, today, add_days
from bw_procurement.utils import check_approval_limit

class AwardDecision(Document):
    def validate(self):
        if self.decision == "Award" and not self.bid:
            frappe.throw("Winning Bid is mandatory when Decision is Award.")
        if self.decision == "Cancel tender" and not (self.reason or "").strip():
            frappe.throw("Reason is mandatory when cancelling a tender.")

    def before_submit(self):
        if self.decision == "Award":
            tender_org = frappe.db.get_value("Tender", self.tender, "organization")
            award_amount = self.amount or frappe.db.get_value("Bid", self.bid, "bid_amount") or 0
            check_approval_limit(tender_org, "Award Tender", award_amount)

    
    def on_submit(self):
        tender = frappe.get_doc("Tender", self.tender)
        policy_name = frappe.db.get_value("Procurement Policy", {"organization": tender.organization}, "name")
        cooling_days = frappe.db.get_value("Procurement Policy", policy_name, "cooling_off_days") if policy_name else 0

        self.db_set("published_on", now_datetime())
        self.db_set("cooling_off_end", add_days(today(), cooling_days or 0))

        bids = frappe.get_all(
            "Bid",
            filters={"tender": self.tender, "status": ["in", ["Opened", "Submitted"]]},
            fields=["name", "bidder"]
        )

        if self.decision == "Award":
            frappe.db.set_value("Tender", self.tender, "status", "Awarded")
            for b in bids:
                outcome = "Awarded" if b.name == self.bid else "Unsuccessful"
                frappe.db.set_value("Bid", b.name, "status", outcome)
                self._notify_bidder(b.bidder, tender.title, outcome)
        else:
            frappe.db.set_value("Tender", self.tender, "status", "Cancelled")
            for b in bids:
                frappe.db.set_value("Bid", b.name, "status", "Unsuccessful")
                self._notify_bidder(b.bidder, tender.title, "Cancelled")

    def _notify_bidder(self, bidder_profile, tender_title, outcome):
        recipients = frappe.get_all(
            "Bidder User",
            filters={"parent": bidder_profile, "parenttype": "Bidder Profile"},
            pluck="user"
        )
        if not recipients:
            return
        try:
            frappe.sendmail(
                recipients=recipients,
                subject=f"Tender Outcome: {tender_title}",
                message=f"Dear Bidder,<br><br>Your submission for tender <b>{tender_title}</b> has the following outcome: <b>{outcome}</b>."
            )
        except frappe.OutgoingEmailError:
            frappe.log_error(f"Outgoing email not configured; skipped notification for {bidder_profile}")


    def before_cancel(self):
        frappe.throw("Award Decisions cannot be cancelled once submitted.")
