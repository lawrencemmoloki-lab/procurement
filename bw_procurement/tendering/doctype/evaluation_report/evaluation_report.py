import frappe
from frappe.model.document import Document
from frappe.rate_limiter import rate_limit

class EvaluationReport(Document):
    @frappe.whitelist()
    @rate_limit(limit=10, seconds=60) 
    def generate_results(self):
        tender_name = frappe.db.get_value("Tender Evaluation", self.tender_evaluation, "tender")
        tender = frappe.get_doc("Tender", tender_name)
        policy_name = frappe.db.get_value("Procurement Policy", {"organization": tender.organization}, "name")
        tolerance = frappe.db.get_value("Procurement Policy", policy_name, "price_tolerance_percent") if policy_name else 0
        tolerance = tolerance or 0
        ref_price = tender.get("reference_price") or 0

        existing_justifications = {r.bid: r.get("justification") for r in self.get("results", []) if r.get("justification")}

        bids = frappe.get_all(
            "Bid",
            filters={"tender": tender_name, "status": "Opened"},
            fields=["name", "bidder", "bid_amount"]
        )
        sheets = frappe.get_all(
            "Evaluation Sheet",
            filters={"tender_evaluation": self.tender_evaluation},
            fields=["bid", "result"]
        )

        self.set("results", [])
        eligible_rows = []

        for b in bids:
            bid_sheets = [s for s in sheets if s.bid == b.name]
            c_votes = sum(1 for s in bid_sheets if s.result == "Compliant")
            nc_votes = sum(1 for s in bid_sheets if s.result == "Non-compliant")
            is_compliant = 1 if (c_votes > nc_votes and c_votes > 0) else 0

            deviation = ((b.bid_amount - ref_price) / ref_price * 100.0) if ref_price > 0 else 0.0
            within_tol = 1 if (ref_price <= 0 or abs(deviation) <= tolerance) else 0
            justification = existing_justifications.get(b.name, "")

            self.append("results", {
                "bid": b.name,
                "bidder": b.bidder,
                "amount": b.bid_amount,
                "compliant_votes": c_votes,
                "non_compliant_votes": nc_votes,
                "compliant": is_compliant,
                "reference_price": ref_price,
                "deviation_percent": round(deviation, 2),
                "within_tolerance": within_tol,
                "justification": justification,
                "rank": 0
            })
            row_obj = self.results[-1]
            # Circular 2 of 2026 para 6: skip out-of-tolerance bids unless justified
            if is_compliant and (within_tol or (justification or "").strip()):
                eligible_rows.append(row_obj)

        eligible_rows.sort(key=lambda r: r.amount or 0)
        for idx, r in enumerate(eligible_rows, start=1):
            r.rank = idx

        self.recommended_bid = eligible_rows[0].bid if eligible_rows else None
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
