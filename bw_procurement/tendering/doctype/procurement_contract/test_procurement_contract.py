import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, now_datetime, today
from unittest.mock import patch

test_ignore = [
    "Tender", "Organization", "Bidder Profile", "Category Code",
    "Currency", "User", "Procurement Policy", "Bid", "Bid Opening",
    "Tender Evaluation", "Evaluation Sheet", "Evaluation Report",
    "Award Decision", "Debrief Request", "Complaint", "Procurement Contract",
    "Supplier", "Purchase Order", "Item", "Company"
]

class TestPostAward(IntegrationTestCase):
    @classmethod
    def setUpClass(cls):
        super(IntegrationTestCase, cls).setUpClass()

    def setUp(self):
        frappe.set_user("Administrator")
        suffix = frappe.generate_hash(length=6)

        self.bidder_a_user = self._make_user("bidder_a@test.bw", ["Bidder"])
        self.bidder_b_user = self._make_user("bidder_b@test.bw", ["Bidder"])
        self.officer_user = self._make_user("officer@test.bw", ["Procurement Officer", "Purchase User"])
        self.eval1_user = self._make_user("eval1@test.bw", ["Evaluator"])
        self.ao_user = self._make_user("ao@test.bw", ["Accounting Officer"])

        company = frappe.db.get_value("Company", {}, "name")
        if not company:
            if not frappe.db.exists("Warehouse Type", "Transit"):
                frappe.get_doc({"doctype": "Warehouse Type", "name": "Transit"}).insert(ignore_permissions=True)
            company = frappe.get_doc({
                "doctype": "Company",
                "company_name": f"Test Co {suffix}",
                "registration_number": f"REG-{frappe.generate_hash(length=6)}",
                "abbr": f"T{suffix[:3]}",
                "default_currency": "BWP",
                "country": "Botswana"
            }).insert(ignore_permissions=True).name

        cat_meta = frappe.get_meta("Category Code")
        cat_data = {"doctype": "Category Code"}
        for df in cat_meta.fields:
            if df.reqd and df.fieldtype in ("Data", "Small Text"):
                cat_data[df.fieldname] = f"CAT-{suffix}"
        self.category = frappe.get_doc(cat_data).insert(ignore_permissions=True)

        self.org = frappe.get_doc({
            "doctype": "Organization",
            "organization_name": f"Ministry Slice4 {suffix}",
            "status": "Approved",
            "company": company
        }).insert(ignore_permissions=True)

        self.policy = frappe.get_doc({
            "doctype": "Procurement Policy",
            "organization": self.org.name,
            "min_opening_witnesses": 1,
            "min_evaluators": 1,
            "cooling_off_days": 10,
            "complaint_decision_days": 20
        }).insert(ignore_permissions=True)

        self.bidder_a = self._make_bidder(f"Alpha {suffix}", self.bidder_a_user)
        self.bidder_b = self._make_bidder(f"Beta {suffix}", self.bidder_b_user)

        self.tender = frappe.get_doc({
            "doctype": "Tender",
            "title": f"Network Upgrade {suffix}",
            "organization": self.org.name,
            "status": "Published",
            "visibility": "Public",
            "description": "Core switches.",
            "categories": [{"category": self.category.name}],
            "closing_datetime": add_days(now_datetime(), 5),
            "currency": "BWP"
        }).insert(ignore_permissions=True)

        frappe.set_user(self.bidder_a_user)
        self.bid_a = frappe.get_doc({"doctype": "Bid", "tender": self.tender.name, "bid_amount": 80000, "integrity_declaration": 1}).insert()

        frappe.set_user(self.bidder_b_user)
        self.bid_b = frappe.get_doc({"doctype": "Bid", "tender": self.tender.name, "bid_amount": 90000, "integrity_declaration": 1}).insert()

        frappe.set_user("Administrator")
        frappe.db.set_value("Tender", self.tender.name, "closing_datetime", add_days(now_datetime(), -1))

        frappe.set_user(self.officer_user)
        opening = frappe.get_doc({
            "doctype": "Bid Opening",
            "tender": self.tender.name,
            "witness": [{"witness_name": "Witness 1", "designation": "Oversight", "confirmed": 1}]
        }).insert()
        opening.submit()

        ev = frappe.get_doc({
            "doctype": "Tender Evaluation",
            "tender": self.tender.name,
            "members": [{"user": self.eval1_user, "role": "Chair", "declaration_signed": 1}]
        }).insert()

        frappe.set_user(self.eval1_user)
        frappe.get_doc({"doctype": "Evaluation Sheet", "tender_evaluation": ev.name, "bid": self.bid_a.name, "result": "Compliant"}).insert()
        frappe.get_doc({"doctype": "Evaluation Sheet", "tender_evaluation": ev.name, "bid": self.bid_b.name, "result": "Compliant"}).insert()

        frappe.set_user(self.officer_user)
        rep = frappe.get_doc({"doctype": "Evaluation Report", "tender_evaluation": ev.name}).insert()
        rep.generate_results()
        rep.save()
        rep.submit()

        self.award = frappe.get_doc({
            "doctype": "Award Decision",
            "tender": self.tender.name,
            "evaluation_report": rep.name,
            "decision": "Award",
            "bid": self.bid_a.name
        }).insert()

        frappe.set_user(self.ao_user)
        self.award.reload()
        self.award.submit()

    def tearDown(self):
        frappe.set_user("Administrator")

    def _make_user(self, email, roles):
        if not frappe.db.exists("User", email):
            frappe.get_doc({
                "doctype": "User", "email": email, "first_name": email.split("@")[0],
                "enabled": 1, "roles": [{"role": r} for r in roles]
            }).insert(ignore_permissions=True)
        else:
            user = frappe.get_doc("User", email)
            user.add_roles(*roles)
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

    def test_complaint_window_notice_email_and_contract_block(self):
        # 1. Lodge complaint during cooling-off & verify notice email has no grounds
        frappe.set_user(self.bidder_b_user)
        with patch("frappe.sendmail") as mock_mail:
            cmp = frappe.get_doc({
                "doctype": "Complaint",
                "tender": self.tender.name,
                "bid": self.bid_b.name,
                "grounds": "SECRET_GROUNDS_TEXT"
            }).insert()
            self.assertTrue(mock_mail.called)
            sent_msg = mock_mail.call_args.kwargs.get("message", "")
            self.assertNotIn("SECRET_GROUNDS_TEXT", sent_msg)

        # Bidder A cannot read Bidder B's complaint
        frappe.set_user(self.bidder_a_user)
        self.assertEqual(len(frappe.get_list("Complaint", filters={"tender": self.tender.name})), 0)

        # 2. Contract blocked while complaint is open & cooling-off active
        frappe.set_user(self.officer_user)
        contract = frappe.get_doc({"doctype": "Procurement Contract", "tender": self.tender.name, "award": self.award.name})
        self.assertRaises(frappe.ValidationError, contract.insert)

        # 3. Dismiss complaint & expire cooling-off
        frappe.set_user(self.ao_user)
        cmp.reload()
        cmp.status = "Dismissed"
        cmp.decision = "No merit found."
        cmp.save()

        frappe.set_user("Administrator")
        frappe.db.set_value("Award Decision", self.award.name, "cooling_off_end", add_days(today(), -1))

        # 4. Complaint rejected after cooling-off
        frappe.set_user(self.bidder_b_user)
        late_cmp = frappe.get_doc({"doctype": "Complaint", "tender": self.tender.name, "grounds": "Late"})
        self.assertRaises(frappe.ValidationError, late_cmp.insert)

    def test_contract_and_purchase_order_creation(self):
        frappe.set_user("Administrator")
        frappe.db.set_value("Award Decision", self.award.name, "cooling_off_end", add_days(today(), -1))

        frappe.set_user(self.officer_user)
        contract = frappe.get_doc({
            "doctype": "Procurement Contract",
            "tender": self.tender.name,
            "award": self.award.name
        }).insert()

        # Bidder isolation: Bidder A sees contract, Bidder B does not
        frappe.set_user(self.bidder_a_user)
        self.assertEqual(len(frappe.get_list("Procurement Contract", filters={"tender": self.tender.name})), 1)
        frappe.set_user(self.bidder_b_user)
        self.assertEqual(len(frappe.get_list("Procurement Contract", filters={"tender": self.tender.name})), 0)

        # Create Purchase Order and verify Supplier links to Bidder Profile
        frappe.set_user(self.officer_user)
        po_name = contract.create_purchase_order()
        self.assertTrue(po_name)
        po_supplier = frappe.db.get_value("Purchase Order", po_name, "supplier")
        self.assertEqual(frappe.db.get_value("Supplier", po_supplier, "bidder_profile"), self.bidder_a.name)
