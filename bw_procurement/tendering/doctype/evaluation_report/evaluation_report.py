import frappe
from frappe.model.document import Document
from frappe.rate_limiter import rate_limit
from frappe.utils import add_days, date_diff, flt, getdate, now_datetime, today

class EvaluationReport(Document):
    @frappe.whitelist()
    @rate_limit(limit=10, seconds=60)
    def approve_technical(self, financial_opening_date=None):
        roles = set(frappe.get_roles())
        if "Accounting Officer" not in roles and "System Manager" not in roles and frappe.session.user != "Administrator":
            frappe.throw("Only the Accounting Officer can approve the Technical Evaluation Report (Reg 55(5)).", frappe.PermissionError)

        if financial_opening_date:
            if date_diff(getdate(financial_opening_date), getdate(today())) < 5:
                frappe.throw("Financial opening date must be at least 5 days after technical approval notice (Reg 60(3)(g)(i)).")
            self.db_set("financial_opening_date", financial_opening_date)

        self.db_set("approved_by_ao", 1)
        self.db_set("ao_approved_on", now_datetime())
        self.db_set("tech_publish_due", add_days(today(), 3))
        return True

    @frappe.whitelist()
    @rate_limit(limit=10, seconds=60)
    def generate_results(self):
        tender_name = frappe.db.get_value("Tender Evaluation", self.tender_evaluation, "tender")
        tender = frappe.get_doc("Tender", tender_name)
        eval_method = tender.get("evaluation_method") or "Least cost"
        policy_name = frappe.db.get_value("Procurement Policy", {"organization": tender.organization}, "name")
        tolerance = flt(frappe.db.get_value("Procurement Policy", policy_name, "price_tolerance_percent")) if policy_name else 0.0
        ref_price = flt(tender.get("reference_price"))

        existing_justifications = {r.bid: r.get("justification") for r in self.get("results", []) if r.get("justification")}
        fin_open = bool(frappe.db.exists("Bid Opening", {"tender": tender_name, "stage": "Financial", "docstatus": 1}))

        bids = frappe.get_all(
            "Bid",
            filters={"tender": tender_name, "status": "Opened"},
            fields=["name", "bidder", "bid_amount", "financial_amount", "bwp_amount", "fx_rate", "financial_returned"],
        )
        sheets = frappe.get_all(
            "Evaluation Sheet",
            filters={"tender_evaluation": self.tender_evaluation},
            fields=["bid", "result", "weighted_score"],
        )

        self.set("results", [])
        eligible_rows = []
        min_tech = flt(tender.get("min_technical_score"))

        bwp_prices = []
        bid_records = []
        for b in bids:
            bid_sheets = [s for s in sheets if s.bid == b.name]
            c_votes = sum(1 for s in bid_sheets if s.result == "Compliant")
            nc_votes = sum(1 for s in bid_sheets if s.result == "Non-compliant")

            avg_tech = round(sum(flt(s.weighted_score) for s in bid_sheets) / len(bid_sheets), 2) if bid_sheets else 0.0
            if eval_method != "Least cost":
                is_compliant = 1 if avg_tech >= min_tech else 0
                frappe.db.set_value("Bid", b.name, {"technical_score": avg_tech, "financial_returned": 0 if is_compliant else 1})
            else:
                is_compliant = 1 if (c_votes > nc_votes and c_votes > 0) else 0

            bwp_val = flt(b.bwp_amount) or (flt(b.financial_amount or b.bid_amount) * (flt(b.fx_rate) or 1.0))
            if is_compliant and bwp_val > 0:
                bwp_prices.append(bwp_val)
            bid_records.append((b, c_votes, nc_votes, is_compliant, avg_tech, bwp_val))

        lowest_bwp = min(bwp_prices) if bwp_prices else 0.0
        tech_w = flt(tender.get("technical_weight")) / 100.0
        cost_w = flt(tender.get("cost_weight")) / 100.0

        for b, c_votes, nc_votes, is_compliant, avg_tech, bwp_val in bid_records:
            fin_score = round((lowest_bwp / bwp_val) * 100.0, 2) if (is_compliant and bwp_val > 0 and lowest_bwp > 0) else 0.0
            if eval_method == "Quality and cost based":
                total_score = round((avg_tech * tech_w) + (fin_score * cost_w), 2) if is_compliant else 0.0
            elif eval_method == "Quality based":
                total_score = avg_tech if is_compliant else 0.0
            else:
                total_score = 0.0

            if fin_open or eval_method == "Least cost":
                frappe.db.set_value("Bid", b.name, {
                    "bwp_amount": bwp_val,
                    "financial_score": fin_score,
                    "total_score": total_score,
                })

            deviation = ((bwp_val - ref_price) / ref_price * 100.0) if ref_price > 0 else 0.0
            within_tol = 1 if (ref_price <= 0 or abs(deviation) <= tolerance) else 0
            justification = existing_justifications.get(b.name, "")
            visible_amount = bwp_val if (fin_open or eval_method == "Least cost") else 0.0

            self.append("results", {
                "bid": b.name,
                "bidder": b.bidder,
                "amount": visible_amount,
                "compliant_votes": c_votes,
                "non_compliant_votes": nc_votes,
                "compliant": is_compliant,
                "reference_price": ref_price,
                "deviation_percent": round(deviation, 2),
                "within_tolerance": within_tol,
                "justification": justification,
                "rank": 0,
            })
            row_obj = self.results[-1]
            row_obj._sort_score = total_score
            row_obj._sort_amount = bwp_val
            if is_compliant and (within_tol or (justification or "").strip()):
                eligible_rows.append(row_obj)

        if eval_method in ("Quality and cost based", "Quality based"):
            eligible_rows.sort(key=lambda r: r._sort_score, reverse=True)
        else:
            eligible_rows.sort(key=lambda r: r._sort_amount or 0)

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
            "evaluator": ["in", members],
        })
        if actual < expected:
            frappe.throw(f"Incomplete evaluation: {actual} of {expected} required evaluation sheets submitted.")
