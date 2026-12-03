import frappe
from frappe.model.document import Document

class EvaluationReport(Document):
    @frappe.whitelist()
    def generate_results(self):
        tender = frappe.db.get_value("Tender Evaluation", self.tender_evaluation, "tender")
        bids = frappe.get_all(
            "Bid",
            filters={"tender": tender, "status": "Opened"},
            fields=["name", "bidder", "bid_amount"]
        )
        sheets = frappe.get_all(
            "Evaluation Sheet",
            filters={"tender_evaluation": self.tender_evaluation},
            fields=["bid", "result"]
        )

        self.set("results", [])
        compliant_rows = []

        for b in bids:
            bid_sheets = [s for s in sheets if s.bid == b.name]
            c_votes = sum(1 for s in bid_sheets if s.result == "Compliant")
            nc_votes = sum(1 for s in bid_sheets if s.result == "Non-compliant")
            is_compliant = 1 if (c_votes > nc_votes and c_votes > 0) else 0

            row = {
                "bid": b.name,
                "bidder": b.bidder,
                "amount": b.bid_amount,
                "compliant_votes": c_votes,
                "non_compliant_votes": nc_votes,
                "compliant": is_compliant,
                "rank": 0
            }
            self.append("results", row)
            if is_compliant:
                compliant_rows.append(self.results[-1])

        compliant_rows.sort(key=lambda r: r.amount or 0)
        for idx, r in enumerate(compliant_rows, start=1):
            r.rank = idx

        self.recommended_bid = compliant_rows[0].bid if compliant_rows else None
        return True

    def before_submit(self):
        tender = frappe.db.get_value("Tender Evaluation", self.tender_evaluation, "tender")
        bids = frappe.get_all("Bid", filters={"tender": tender, "status": "Opened"}, pluck="name")
        members = frappe.get_all("Evaluation Member", filters={"parent": self.tender_evaluation}, pluck="user")

        expected = len(bids) * len(members)
        actual = frappe.db.count("Evaluation Sheet", {
            "tender_evaluation": self.tender_evaluation,
            "bid": ["in", bids],
            "evaluator": ["in", members]
        })
        if actual < expected:
            frappe.throw(f"Incomplete evaluation: {actual} of {expected} required evaluation sheets submitted.")
