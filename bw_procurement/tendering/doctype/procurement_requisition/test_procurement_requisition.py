import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, now_datetime
from frappe.model.workflow import apply_workflow


test_ignore = [
    "Tender", "Organization", "Bidder Profile", "Category Code",
    "Currency", "User", "Procurement Policy", "Bid", "Bid Opening",
    "Tender Evaluation", "Evaluation Sheet", "Evaluation Report",
    "Award Decision", "Annual Procurement Plan", "Procurement Requisition", "Fiscal Year"
]

class TestPreTenderGovernance(IntegrationTestCase):
    @classmethod
    def setUpClass(cls):
        super(IntegrationTestCase, cls).setUpClass()

    def setUp(self):
        frappe.set_user("Administrator")
        suffix = frappe.generate_hash(length=6)

        self.officer_user = self._make_user("officer@test.bw", ["Procurement Officer"])
        self.finance_user = self._make_user("finance@test.bw", ["Finance Officer"])
        self.ao_user = self._make_user("ao@test.bw", ["Accounting Officer"])
        self.eval_user = self._make_user("eval1@test.bw", ["Evaluator"])
        self.bidder_a_user = self._make_user("bidder_a@test.bw", ["Bidder"])
        self.bidder_b_user = self._make_user("bidder_b@test.bw", ["Bidder"])

        cat_meta = frappe.get_meta("Category Code")
        cat_data = {"doctype": "Category Code"}
        for df in cat_meta.fields:
            if df.reqd and df.fieldtype in ("Data", "Small Text"):
                cat_data[df.fieldname] = f"CAT-{suffix}"
        self.category = frappe.get_doc(cat_data).insert(ignore_permissions=True)

        self.org = frappe.get_doc({
            "doctype": "Organization",
            "organization_name": f"Public Ministry {suffix}",
            "status": "Approved",
        }).insert(ignore_permissions=True)

        self.policy = frappe.get_doc({
            "doctype": "Procurement Policy",
            "organization": self.org.name,
            "require_requisition": 1,
            "require_funds_confirmation": 1,
            "price_tolerance_percent": 15.0,
            "min_opening_witnesses": 1,
            "min_evaluators": 1,
            "method_rules": [
                {"method": "Open domestic bidding", "min_bidding_period_days": 14, "needs_justification": 0},
                {"method": "Request for quotations", "min_bidding_period_days": 7, "needs_justification": 1}
            ],
            "approval_limits": [
                {"action": "Approve Requisition", "role": "Procurement Officer", "max_value": 50000},
                {"action": "Approve Requisition", "role": "Accounting Officer", "max_value": 500000},
                {"action": "Award Tender", "role": "Accounting Officer", "max_value": 500000}
            ]
        }).insert(ignore_permissions=True)

    def tearDown(self):
        frappe.set_user("Administrator")

    def _make_user(self, email, roles):
        if not frappe.db.exists("User", email):
            frappe.get_doc({
                "doctype": "User", "email": email, "first_name": email.split("@")[0],
                "enabled": 1, "roles": [{"role": r} for r in roles]
            }).insert(ignore_permissions=True)
        else:
            frappe.get_doc("User", email).add_roles(*roles)
        return email

    def test_requisition_outside_plan_and_approval_limits(self):
        frappe.set_user(self.officer_user)
        # 1. Outside plan without justification fails
        req = frappe.get_doc({
            "doctype": "Procurement Requisition",
            "organization": self.org.name,
            "user_department": "IT",
            "items": [{"description": "Servers", "quantity": 1, "estimated_unit_cost": 100000}]
        })
        self.assertRaises(frappe.ValidationError, req.insert)

        # 2. Add justification -> inserts, Finance confirms, Officer over 50k limit is blocked
        req.outside_plan_justification = "Urgent security replacement"
        req.insert()

                # Confirm funds as Finance Officer
        frappe.set_user(self.finance_user)
        req.reload()
        req.funds_reference = "VOTE-2026-99"
        req.save()
        apply_workflow(req, "Confirm Funds")

        # Officer over 50k limit is blocked
        frappe.set_user(self.officer_user)
        req.reload()
        self.assertRaises(frappe.PermissionError, apply_workflow, req, "Approve")

        # Accounting Officer within 500k limit succeeds & submits (docstatus == 1)
        frappe.set_user(self.ao_user)
        req.reload()
        apply_workflow(req, "Approve")
        req.reload()
        self.assertEqual(req.docstatus, 1)


        # 3. Accounting Officer within 500k limit succeeds
        frappe.set_user(self.ao_user)
        req.reload()
        req.workflow_state = "Approved"
        req.save()
        self.assertEqual(req.docstatus, 1)

    def test_tender_publish_gates_and_price_reasonableness(self):
        # Create an approved requisition
        frappe.set_user(self.ao_user)
        req = frappe.get_doc({
            "doctype": "Procurement Requisition",
            "organization": self.org.name,
            "user_department": "IT",
            "outside_plan_justification": "Approved urgent item",
            "items": [{"description": "Switches", "quantity": 1, "estimated_unit_cost": 100000}]
        }).insert()
        frappe.set_user(self.finance_user)
        req.reload()
        req.funds_reference = "VOTE-2026-100"
        req.save()
        apply_workflow(req, "Confirm Funds")

        frappe.set_user(self.ao_user)
        req.reload()
        apply_workflow(req, "Approve")
        req.reload()


        # Non-open method without justification fails
        frappe.set_user(self.officer_user)
        bad_tender = frappe.get_doc({
            "doctype": "Tender",
            "title": "RFQ No Just",
            "organization": self.org.name,
            "method": "Request for quotations",
            "visibility": "Public",
            "description": "Test",
            "categories": [{"category": self.category.name}],
            "closing_datetime": add_days(now_datetime(), 10),
            "currency": "BWP"
        })

        self.assertRaises(frappe.ValidationError, bad_tender.insert)

        # Publish without requisition fails
        t = frappe.get_doc({
            "doctype": "Tender",
            "title": "Open Tender",
            "organization": self.org.name,
            "method": "Open domestic bidding",
            "visibility": "Public",
            "description": "Test",
            "categories": [{"category": self.category.name}],
            "closing_datetime": add_days(now_datetime(), 5),
            "reference_price": 100000,
            "currency": "BWP"
        }).insert()
        self.assertRaises(frappe.ValidationError, t.publish)

        # Attach requisition, but 5-day period fails 14-day rule
        t.requisition = req.name
        t.save()
        self.assertRaises(frappe.ValidationError, t.publish)

        # Fix closing to 16 days -> publish succeeds
        t.closing_datetime = add_days(now_datetime(), 16)
        t.save()
        t.publish()
        self.assertEqual(t.status, "Published")

        # Price reasonableness: Bid A (130k = +30% > 15% tolerance, no justification) skipped in favor of Bid B (110k = +10%)
        bp_a = frappe.get_doc({"doctype": "Bidder Profile", "company_name": f"A-{frappe.generate_hash(length=4)}", "registration_number": f"R1-{frappe.generate_hash(length=4)}", "ppra_registration_number": "P1", "ppra_expiry_date": add_days(now_datetime(), 100).date(), "categories": [{"category": self.category.name}], "users": [{"user": self.bidder_a_user}]}).insert(ignore_permissions=True)
        frappe.db.set_value("Bidder Profile", bp_a.name, "status", "Verified")

        bp_b = frappe.get_doc({"doctype": "Bidder Profile", "company_name": f"B-{frappe.generate_hash(length=4)}", "registration_number": f"R2-{frappe.generate_hash(length=4)}", "ppra_registration_number": "P2", "ppra_expiry_date": add_days(now_datetime(), 100).date(), "categories": [{"category": self.category.name}], "users": [{"user": self.bidder_b_user}]}).insert(ignore_permissions=True)
        frappe.db.set_value("Bidder Profile", bp_b.name, "status", "Verified")

        frappe.set_user(self.bidder_a_user)
        bid_a = frappe.get_doc({"doctype": "Bid", "tender": t.name, "bid_amount": 130000, "integrity_declaration": 1}).insert()
        frappe.set_user(self.bidder_b_user)
        bid_b = frappe.get_doc({"doctype": "Bid", "tender": t.name, "bid_amount": 110000, "integrity_declaration": 1}).insert()

        frappe.set_user("Administrator")
        frappe.db.set_value("Tender", t.name, "closing_datetime", add_days(now_datetime(), -1))

        frappe.set_user(self.officer_user)
        op = frappe.get_doc({"doctype": "Bid Opening", "tender": t.name, "witness": [{"witness_name": "W1", "confirmed": 1}]}).insert()
        op.submit()

        ev = frappe.get_doc({"doctype": "Tender Evaluation", "tender": t.name, "members": [{"user": self.eval_user, "role": "Chair", "declaration_signed": 1}]}).insert()
        frappe.set_user(self.eval_user)
        frappe.get_doc({"doctype": "Evaluation Sheet", "tender_evaluation": ev.name, "bid": bid_a.name, "result": "Compliant"}).insert()
        frappe.get_doc({"doctype": "Evaluation Sheet", "tender_evaluation": ev.name, "bid": bid_b.name, "result": "Compliant"}).insert()

        frappe.set_user(self.officer_user)
        rep = frappe.get_doc({"doctype": "Evaluation Report", "tender_evaluation": ev.name}).insert()
        rep.generate_results()
        rep.save()

        # Bid A (+30%, unjustified) is skipped; Bid B (+10%, within 15%) is recommended
        self.assertEqual(rep.recommended_bid, bid_b.name)
