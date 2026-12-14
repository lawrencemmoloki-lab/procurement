import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, now_datetime


test_ignore = [
    "Tender", "Organization", "Bidder Profile", "Category Code",
    "Currency", "User", "Procurement Policy", "Bid", "Bid Opening",
    "Tender Evaluation", "Evaluation Sheet", "Evaluation Report", "Award Decision"
]


class TestEvaluationAndAward(IntegrationTestCase):
    @classmethod
    def setUpClass(cls):
        super(IntegrationTestCase, cls).setUpClass()

    def setUp(self):
        frappe.set_user("Administrator")
        suffix = frappe.generate_hash(length=6)

        self.bidder_a_user = self._make_user("bidder_a@test.bw", ["Bidder"])
        self.bidder_b_user = self._make_user("bidder_b@test.bw", ["Bidder"])
        self.officer_user = self._make_user("officer@test.bw", ["Procurement Officer"])
        self.eval1_user = self._make_user("eval1@test.bw", ["Evaluator"])
        self.eval2_user = self._make_user("eval2@test.bw", ["Evaluator"])
        self.eval3_user = self._make_user("eval3@test.bw", ["Evaluator"])
        self.ao_user = self._make_user("ao@test.bw", ["Accounting Officer"])

        cat_meta = frappe.get_meta("Category Code")
        cat_data = {"doctype": "Category Code"}
        for df in cat_meta.fields:
            if df.reqd and df.fieldtype in ("Data", "Small Text"):
                cat_data[df.fieldname] = f"CAT-{suffix}"
        self.category = frappe.get_doc(cat_data).insert(ignore_permissions=True)

        self.org = frappe.get_doc({
            "doctype": "Organization",
            "organization_name": f"Ministry Slice3 {suffix}",
            "status": "Approved",
        }).insert(ignore_permissions=True)

        self.policy = frappe.get_doc({
            "doctype": "Procurement Policy",
            "organization": self.org.name,
            "min_opening_witnesses": 1,
            "min_evaluators": 3,
            "cooling_off_days": 10
        }).insert(ignore_permissions=True)

        self.bidder_a = self._make_bidder(f"Alpha {suffix}", self.bidder_a_user)
        self.bidder_b = self._make_bidder(f"Beta {suffix}", self.bidder_b_user)

        self.tender = frappe.get_doc({
            "doctype": "Tender",
            "title": f"Server Infrastructure {suffix}",
            "organization": self.org.name,
            "status": "Published",
            "visibility": "Public",
            "description": "Supply of rack servers.",
            "categories": [{"category": self.category.name}],
            "closing_datetime": add_days(now_datetime(), 5),
            "currency": "BWP"
        }).insert(ignore_permissions=True)

        # Submit two bids
        frappe.set_user(self.bidder_a_user)
        self.bid_a = frappe.get_doc({
            "doctype": "Bid", "tender": self.tender.name, "bid_amount": 120000, "integrity_declaration": 1
        }).insert()

        frappe.set_user(self.bidder_b_user)
        self.bid_b = frappe.get_doc({
            "doctype": "Bid", "tender": self.tender.name, "bid_amount": 100000, "integrity_declaration": 1
        }).insert()

        # Close tender & submit Bid Opening (using 'witness' fieldname)
        frappe.set_user("Administrator")
        frappe.db.set_value("Tender", self.tender.name, "closing_datetime", add_days(now_datetime(), -1))
        frappe.set_user(self.officer_user)
        self.opening = frappe.get_doc({
            "doctype": "Bid Opening",
            "tender": self.tender.name,
            "witness": [{"witness_name": "Witness 1", "designation": "Oversight", "confirmed": 1}]
        }).insert()
        self.opening.submit()

        # Create Tender Evaluation with 3 members (eval3 unsigned initially)
        self.evaluation = frappe.get_doc({
            "doctype": "Tender Evaluation",
            "tender": self.tender.name,
            "members": [
                {"user": self.eval1_user, "role": "Chair", "declaration_signed": 1},
                {"user": self.eval2_user, "role": "Member", "declaration_signed": 1},
                {"user": self.eval3_user, "role": "Member", "declaration_signed": 0},
            ]
        }).insert()

    def tearDown(self):
        frappe.set_user("Administrator")

    def _make_user(self, email, roles):
        if not frappe.db.exists("User", email):
            frappe.get_doc({
                "doctype": "User", "email": email, "first_name": email.split("@")[0],
                "enabled": 1, "roles": [{"role": r} for r in roles]
            }).insert(ignore_permissions=True)
        return email

    def _make_bidder(self, name, user):
        bp = frappe.get_doc({
            "doctype": "Bidder Profile",
            "company_name": name,
            "registration_number": f"REG-{frappe.generate_hash(length=5)}",
            "ppra_registration_number": f"PPRA-{frappe.generate_hash(length=5)}",
            "ppra_expiry_date": add_days(now_datetime(), 365).date(),
            "categories": [{"category": self.category.name}],
            "users": [{"user": user}]
        }).insert(ignore_permissions=True)
        frappe.db.set_value("Bidder Profile", bp.name, "status", "Verified")
        return bp

    def test_evaluator_without_signed_declaration_sees_no_bids(self):
        frappe.set_user(self.eval3_user)
        self.assertFalse(frappe.has_permission("Bid", doc=self.bid_a, user=self.eval3_user))
        self.assertEqual(len(frappe.get_list("Bid", filters={"tender": self.tender.name})), 0)

        # Signed evaluator DOES see bids
        frappe.set_user(self.eval1_user)
        self.assertTrue(frappe.has_permission("Bid", doc=self.bid_a, user=self.eval1_user))

    def test_duplicate_sheets_rejected(self):
        frappe.set_user(self.eval1_user)
        frappe.get_doc({
            "doctype": "Evaluation Sheet",
            "tender_evaluation": self.evaluation.name,
            "bid": self.bid_a.name,
            "result": "Compliant"
        }).insert()

        dup = frappe.get_doc({
            "doctype": "Evaluation Sheet",
            "tender_evaluation": self.evaluation.name,
            "bid": self.bid_a.name,
            "result": "Compliant"
        })
        self.assertRaises(frappe.ValidationError, dup.insert)

    def test_majority_ranking_incomplete_submit_and_award(self):
        # Sign eval3 declaration
        frappe.set_user("Administrator")
        frappe.db.set_value("Evaluation Member", {"parent": self.evaluation.name, "user": self.eval3_user}, "declaration_signed", 1)

        votes = [
            (self.eval1_user, self.bid_a.name, "Compliant", ""),
            (self.eval2_user, self.bid_a.name, "Compliant", ""),
            (self.eval3_user, self.bid_a.name, "Non-compliant", "Missing spec"),
            (self.eval1_user, self.bid_b.name, "Non-compliant", "Tax expired"),
            (self.eval2_user, self.bid_b.name, "Non-compliant", "Tax expired"),
        ]
        for u, b, res, rem in votes:
            frappe.set_user(u)
            frappe.get_doc({
                "doctype": "Evaluation Sheet",
                "tender_evaluation": self.evaluation.name,
                "bid": b,
                "result": res,
                "remarks": rem
            }).insert()

        frappe.set_user(self.officer_user)
        report = frappe.get_doc({
            "doctype": "Evaluation Report",
            "tender_evaluation": self.evaluation.name
        }).insert()
        report.generate_results()
        report.save()

        # Majority rule: bid_a is recommended despite higher price because bid_b failed compliance
        self.assertEqual(report.recommended_bid, self.bid_a.name)

        # Incomplete sheets must block submission
        self.assertRaises(frappe.ValidationError, report.submit)

        # Add final missing sheet and submit report
        frappe.set_user(self.eval3_user)
        frappe.get_doc({
            "doctype": "Evaluation Sheet",
            "tender_evaluation": self.evaluation.name,
            "bid": self.bid_b.name,
            "result": "Compliant"
        }).insert()

        frappe.set_user(self.officer_user)
        report.reload()
        report.submit()


        # Officer creates Award Decision, but CANNOT submit it
        award = frappe.get_doc({
            "doctype": "Award Decision",
            "tender": self.tender.name,
            "evaluation_report": report.name,
            "decision": "Award",
            "bid": self.bid_a.name
        }).insert()
        self.assertRaises(frappe.PermissionError, award.submit)

        # Accounting Officer submits Award Decision
        frappe.set_user(self.ao_user)
        award.reload()
        award.submit()

        self.assertEqual(frappe.db.get_value("Bid", self.bid_a.name, "status"), "Awarded")
        self.assertEqual(frappe.db.get_value("Bid", self.bid_b.name, "status"), "Unsuccessful")
        self.assertEqual(frappe.db.get_value("Tender", self.tender.name, "status"), "Awarded")

        # Verify queued emails contain NO bid amounts
                # Verify bidder notification emails contain NO bid amounts
        from unittest.mock import patch
        with patch("frappe.sendmail") as mock_mail:
            award._notify_bidder(self.bidder_a.name, self.tender.title, "Awarded")
            self.assertTrue(mock_mail.called)
            sent_msg = mock_mail.call_args.kwargs.get("message", "")
            self.assertIn("Awarded", sent_msg)
            self.assertNotIn("120000", sent_msg)
            self.assertNotIn("100000", sent_msg)
