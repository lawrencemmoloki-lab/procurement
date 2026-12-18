import frappe
from frappe.model.document import Document
from frappe.utils import getdate, now_datetime, today

class BidOpening(Document):
    def validate(self):
        tender = frappe.get_doc("Tender", self.tender)
        if now_datetime() < tender.closing_datetime:
            frappe.throw("Cannot open bids before the tender closing date and time.")

        policy_name = frappe.db.get_value("Procurement Policy", {"organization": tender.organization}, "name")
        min_witnesses = frappe.db.get_value("Procurement Policy", policy_name, "min_opening_witnesses") if policy_name else 0
        
        if len(self.get("witness", [])) < (min_witnesses or 0):
            frappe.throw(f"At least {min_witnesses} witnesses are required by policy.")

        sub_method = tender.get("submission_method") or "Single envelope"
        stage = self.get("stage") or "Single"

        if sub_method == "Dual envelope" and stage == "Single":
            frappe.throw("Dual envelope tenders must use Technical and Financial opening stages (Reg 49).")
        if sub_method == "Single envelope" and stage != "Single":
            frappe.throw("Single envelope tenders must use the Single opening stage.")

        if stage == "Financial":
            if not frappe.db.exists("Bid Opening", {"tender": self.tender, "stage": "Technical", "docstatus": 1}):
                frappe.throw("Technical Opening must be submitted before Financial Opening.")

            te_name = frappe.db.get_value("Tender Evaluation", {"tender": self.tender}, "name")
            report = frappe.db.get_value(
                "Evaluation Report",
                {"tender_evaluation": te_name, "docstatus": 1},
                ["name", "approved_by_ao", "financial_opening_date"],
                as_dict=True,
            ) if te_name else None

            if not report or not report.approved_by_ao:
                frappe.throw("Technical Evaluation Report must be approved by the Accounting Officer before Financial Opening (Reg 60(3)(f)(iv)).")

            if report.financial_opening_date and getdate(today()) < getdate(report.financial_opening_date):
                frappe.throw(f"Financial Opening cannot occur before the scheduled notice date {report.financial_opening_date} (Reg 60(3)(g)(i)).")

    def before_submit(self):
        self.opened_on = now_datetime()
        self.opened_by = frappe.session.user
        self.set("bids", [])
        stage = self.get("stage") or "Single"

        if stage == "Financial":
            submitted_bids = frappe.get_all(
                "Bid",
                filters={"tender": self.tender, "status": "Opened", "financial_returned": 0},
                fields=["name", "bidder", "bid_amount", "financial_amount"],
            )
            for b in submitted_bids:
                self.append("bids", {
                    "bid": b.name,
                    "bidder": b.bidder,
                    "amount": b.financial_amount or b.bid_amount,
                })
        else:
            submitted_bids = frappe.get_all(
                "Bid",
                filters={"tender": self.tender, "status": "Submitted"},
                fields=["name", "bidder", "bid_amount"],
            )
            for b in submitted_bids:
                opened_amount = 0 if stage == "Technical" else b.bid_amount
                self.append("bids", {
                    "bid": b.name,
                    "bidder": b.bidder,
                    "amount": opened_amount,
                })

    def on_submit(self):
        stage = self.get("stage") or "Single"
        if stage in ("Single", "Technical"):
            for row in self.get("bids", []):
                frappe.db.set_value("Bid", row.bid, "status", "Opened")
            frappe.db.set_value("Tender", self.tender, "status", "Closed")

    def before_cancel(self):
        frappe.throw("Bid Openings cannot be cancelled once submitted.")
