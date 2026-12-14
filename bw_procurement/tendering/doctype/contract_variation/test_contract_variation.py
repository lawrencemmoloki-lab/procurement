import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, nowdate, now_datetime
from bw_procurement.tasks import check_ppra_expiry


test_ignore = [
    "Tender", "Organization", "Bidder Profile", "Category Code",
    "Currency", "User", "Procurement Policy", "Bid", "Bid Opening",
    "Tender Evaluation", "Evaluation Sheet", "Evaluation Report",
    "Award Decision", "Procurement Contract", "Contract Variation"
]


class TestContractVariationAndCompliance(IntegrationTestCase):
    @classmethod
    def setUpClass(cls):
        super(IntegrationTestCase, cls).setUpClass()

    def setUp(self):
        frappe.set_user("Administrator")
        self.suffix = frappe.generate_hash(length=6)

        self.org = frappe.get_doc({
            "doctype": "Organization",
            "organization_name": f"Ministry CI {self.suffix}",
            "status": "Approved",
        }).insert(ignore_permissions=True)

        cat_meta = frappe.get_meta("Category Code")
        cat_data = {"doctype": "Category Code"}
        for df in cat_meta.fields:
            if df.reqd and df.fieldtype in ("Data", "Small Text"):
                cat_data[df.fieldname] = f"CAT-{self.suffix}"
        self.category = frappe.get_doc(cat_data).insert(ignore_permissions=True)

        self.bidder = frappe.get_doc({
            "doctype": "Bidder Profile",
            "company_name": f"Valid Bidder {self.suffix}",
            "registration_number": f"REG-V-{self.suffix}",
            "ppra_registration_number": f"PPRA-V-{self.suffix}",
            "ppra_expiry_date": add_days(nowdate(), 365),
            "categories": [{"category": self.category.name}]
        }).insert(ignore_permissions=True)
        frappe.db.set_value("Bidder Profile", self.bidder.name, "status", "Verified")

    def tearDown(self):
        frappe.set_user("Administrator")

    def _make_tender_and_award(self, is_sensitive=0, status="Published"):
        tender = frappe.get_doc({
            "doctype": "Tender",
            "title": f"Tender {frappe.generate_hash(length=5)}",
            "organization": self.org.name,
            "status": "Published",
            "visibility": "Public",
            "is_sensitive": is_sensitive,
            "description": "Test tender.",
            "categories": [{"category": self.category.name}],
            "closing_datetime": add_days(now_datetime(), 5),
            "currency": "BWP"
        }).insert(ignore_permissions=True)

        bid = frappe.get_doc({
            "doctype": "Bid",
            "tender": tender.name,
            "bidder": self.bidder.name,
            "bid_amount": 100000,
            "integrity_declaration": 1
        }).insert(ignore_permissions=True)

        if status != "Published":
            frappe.db.set_value("Tender", tender.name, "status", status)

        ev = frappe.get_doc({
            "doctype": "Tender Evaluation",
            "tender": tender.name,
            "members": [{"user": "Administrator", "role": "Chair", "declaration_signed": 1}]
        }).insert(ignore_permissions=True)

        rep = frappe.get_doc({
            "doctype": "Evaluation Report",
            "tender_evaluation": ev.name
        }).insert(ignore_permissions=True)
        frappe.db.set_value("Evaluation Report", rep.name, "docstatus", 1)

        award = frappe.get_doc({
            "doctype": "Award Decision",
            "tender": tender.name,
            "evaluation_report": rep.name,
            "decision": "Award",
            "bid": bid.name
        }).insert(ignore_permissions=True)
        frappe.db.set_value("Award Decision", award.name, {
            "docstatus": 1,
            "amount": 100000,
            "cooling_off_end": add_days(nowdate(), -1)
        })
        return tender, bid, award

    def test_variation_exceeding_25_percent_rejected(self):
        tender, bid, award = self._make_tender_and_award()

        contract = frappe.get_doc({
            "doctype": "Procurement Contract",
            "tender": tender.name,
            "award": award.name,
            "bid": bid.name,
            "bidder": self.bidder.name,
            "contract_value": 100000,
            "status": "Active"
        }).insert(ignore_permissions=True)

        # Variation of 30,000 (30% > 25% PPRA statutory ceiling) must fail
        variation = frappe.get_doc({
            "doctype": "Contract Variation",
            "contract": contract.name,
            "type": "Variation",
            "amount_change": 30000,
            "reason": "Scope expansion"
        })
        self.assertRaises(frappe.ValidationError, variation.insert)

    def test_check_ppra_expiry_is_idempotent(self):
        bp = frappe.get_doc({
            "doctype": "Bidder Profile",
            "company_name": f"Expired Co {self.suffix}",
            "registration_number": f"REG-{self.suffix}",
            "ppra_registration_number": f"PPRA-{self.suffix}",
            "ppra_expiry_date": add_days(nowdate(), -5),
            "categories": [{"category": self.category.name}]
        }).insert(ignore_permissions=True)

        # First run marks ppra_status as Expired
        check_ppra_expiry()
        bp.reload()
        self.assertEqual(bp.ppra_status, "Expired")

        # Second run is idempotent
        check_ppra_expiry()
        bp.reload()
        self.assertEqual(bp.ppra_status, "Expired")

    def test_public_awards_excludes_sensitive_and_cancelled(self):
        from bw_procurement.www.awards import get_context

        pub_tender, _, _ = self._make_tender_and_award(is_sensitive=0, status="Awarded")
        sens_tender, _, _ = self._make_tender_and_award(is_sensitive=1, status="Awarded")
        canc_tender, _, _ = self._make_tender_and_award(is_sensitive=0, status="Cancelled")

        ctx = frappe._dict()
        get_context(ctx)
        visible_tenders = [a["tender_name"] for a in ctx.awards]

        self.assertIn(pub_tender.name, visible_tenders)
        self.assertNotIn(sens_tender.name, visible_tenders)
        self.assertNotIn(canc_tender.name, visible_tenders)

    def test_procurement_record_report_output(self):
        from frappe.desk.query_report import run
        tender, _, _ = self._make_tender_and_award()
        if frappe.db.exists("Report", "Procurement Record"):
            result = run("Procurement Record", filters={"tender": tender.name})
            self.assertIn("columns", result)
            self.assertIn("result", result)
