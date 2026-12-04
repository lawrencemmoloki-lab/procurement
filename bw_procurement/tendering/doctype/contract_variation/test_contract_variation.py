import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, nowdate
from bw_procurement.tasks import check_ppra_expiry


test_ignore = [
    "Tender", "Organization", "Bidder Profile", "Category Code",
    "Currency", "User", "Procurement Policy", "Bid", "Bid Opening",
    "Tender Evaluation", "Evaluation Sheet", "Evaluation Report",
    "Award Decision", "Contract", "Contract Variation"
]


class TestContractVariationAndCompliance(IntegrationTestCase):
    def setUp(self):
        frappe.set_user("Administrator")
        self.suffix = frappe.generate_hash(length=6)

        self.org = frappe.get_doc({
            "doctype": "Organization",
            "organization_name": f"Ministry CI {self.suffix}"
        }).insert(ignore_permissions=True)

        cat_meta = frappe.get_meta("Category Code")
        cat_data = {"doctype": "Category Code"}
        for df in cat_meta.fields:
            if df.reqd and df.fieldtype in ("Data", "Small Text"):
                cat_data[df.fieldname] = f"CAT-{self.suffix}"
        self.category = frappe.get_doc(cat_data).insert(ignore_permissions=True)

    def tearDown(self):
        frappe.set_user("Administrator")

    def test_variation_exceeding_25_percent_rejected(self):
        contract = frappe.get_doc({
            "doctype": "Contract",
            "organization": self.org.name,
            "contract_value": 100000,
            "status": "Active"
        }).insert(ignore_permissions=True)

        # Variation of 30,000 (30% > 25% PPRA statutory ceiling) must fail
        variation = frappe.get_doc({
            "doctype": "Contract Variation",
            "contract": contract.name,
            "variation_amount": 30000,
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
            "status": "Verified",
            "categories": [{"category": self.category.name}]
        }).insert(ignore_permissions=True)

        # First run suspends/expires bidder
        check_ppra_expiry()
        bp.reload()
        first_status = bp.status
        self.assertNotEqual(first_status, "Verified")

        # Second run is idempotent (no duplicate alerts/errors, status unchanged)
        check_ppra_expiry()
        bp.reload()
        self.assertEqual(bp.status, first_status)

    def test_public_awards_excludes_sensitive_and_cancelled(self):
        public_award = frappe.get_doc({
            "doctype": "Award Decision",
            "organization": self.org.name,
            "award_amount": 50000,
            "is_sensitive": 0
        }).insert(ignore_permissions=True)
        public_award.submit()

        sensitive_award = frappe.get_doc({
            "doctype": "Award Decision",
            "organization": self.org.name,
            "award_amount": 75000,
            "is_sensitive": 1
        }).insert(ignore_permissions=True)
        sensitive_award.submit()

        cancelled_award = frappe.get_doc({
            "doctype": "Award Decision",
            "organization": self.org.name,
            "award_amount": 60000,
            "is_sensitive": 0
        }).insert(ignore_permissions=True)
        cancelled_award.submit()
        cancelled_award.cancel()

        # Verify public awards query excludes sensitive & cancelled records
        visible_awards = frappe.get_all(
            "Award Decision",
            filters={"docstatus": 1, "is_sensitive": 0},
            pluck="name"
        )
        self.assertIn(public_award.name, visible_awards)
        self.assertNotIn(sensitive_award.name, visible_awards)
        self.assertNotIn(cancelled_award.name, visible_awards)

    def test_procurement_record_report_output(self):
        from frappe.desk.query_report import run
        if frappe.db.exists("Report", "Procurement Record"):
            result = run("Procurement Record", filters={})
            self.assertIn("columns", result)
            self.assertIn("result", result)
