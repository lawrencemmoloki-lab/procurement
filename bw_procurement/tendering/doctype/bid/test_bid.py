import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, now_datetime


test_ignore = ["Tender", "Organization", "Bidder Profile", "Category Code", "Currency", "User", "Procurement Policy"]


class TestBid(IntegrationTestCase):
    @classmethod
    def setUpClass(cls):
        # Skip Frappe's automatic recursive fixture generator since setUp() creates all required docs
        super(IntegrationTestCase, cls).setUpClass()

    def setUp(self):
        frappe.set_user("Administrator")
        suffix = frappe.generate_hash(length=6)

        # Create test users if they don't exist
        self.bidder_a_user = self._make_user("bidder_a@test.bw", ["Bidder"])
        self.bidder_b_user = self._make_user("bidder_b@test.bw", ["Bidder"])
        self.officer_user = self._make_user("officer@test.bw", ["Procurement Officer"])

        # Create a test Category Code (adapts to whatever naming/fields Category Code uses)
        cat_meta = frappe.get_meta("Category Code")
        cat_data = {"doctype": "Category Code"}
        for df in cat_meta.fields:
            if df.reqd and df.fieldtype in ("Data", "Small Text"):
                cat_data[df.fieldname] = f"CAT-{suffix}"
        self.category = frappe.get_doc(cat_data).insert(ignore_permissions=True)

        # Create unique Organization per test run
        self.org = frappe.get_doc({
            "doctype": "Organization",
            "organization_name": f"Test Ministry BW {suffix}",
            "status": "Approved",
        }).insert(ignore_permissions=True)

        # Create Verified Bidder A (with matching category) & Unverified Bidder B
        self.bidder_a = frappe.get_doc({
            "doctype": "Bidder Profile",
            "company_name": f"Alpha Supplies {suffix}",
            "registration_number": f"BW-REG-A-{suffix}",
            "ppra_registration_number": f"PPRA-A-{suffix}",
            "ppra_expiry_date": add_days(now_datetime(), 365).date(),
            "categories": [{"category": self.category.name}],
            "users": [{"user": self.bidder_a_user}]
        }).insert(ignore_permissions=True)
        frappe.db.set_value("Bidder Profile", self.bidder_a.name, "status", "Verified")

        self.bidder_b = frappe.get_doc({
            "doctype": "Bidder Profile",
            "company_name": f"Beta Traders {suffix}",
            "registration_number": f"BW-REG-B-{suffix}",
            "ppra_expiry_date": add_days(now_datetime(), 365).date(),
            "users": [{"user": self.bidder_b_user}]
        }).insert(ignore_permissions=True)

        # Create a Published Open Tender with description & categories
        self.tender = frappe.get_doc({
            "doctype": "Tender",
            "title": f"Supply of Laptops {suffix}",
            "organization": self.org.name,
            "status": "Published",
            "visibility": "Public",
            "description": "Supply and delivery of 50 enterprise laptops.",
            "categories": [{"category": self.category.name}],
            "closing_datetime": add_days(now_datetime(), 5),
            "currency": "BWP"
        }).insert(ignore_permissions=True)

    def tearDown(self):
        frappe.set_user("Administrator")

    def _make_user(self, email, roles):
        if not frappe.db.exists("User", email):
            frappe.get_doc({
                "doctype": "User",
                "email": email,
                "first_name": email.split("@")[0],
                "enabled": 1,
                "roles": [{"role": r} for r in roles]
            }).insert(ignore_permissions=True)
        return email

    def test_unverified_bidder_cannot_submit(self):
        frappe.set_user(self.bidder_b_user)
        bid = frappe.get_doc({
            "doctype": "Bid",
            "tender": self.tender.name,
            "bid_amount": 50000,
            "integrity_declaration": 1
        })
        self.assertRaises(frappe.ValidationError, bid.insert)

    def test_cannot_submit_after_closing(self):
        frappe.db.set_value("Tender", self.tender.name, "closing_datetime", add_days(now_datetime(), -1))
        frappe.set_user(self.bidder_a_user)
        bid = frappe.get_doc({
            "doctype": "Bid",
            "tender": self.tender.name,
            "bid_amount": 50000,
            "integrity_declaration": 1
        })
        self.assertRaises(frappe.ValidationError, bid.insert)

    def test_duplicate_active_bid_rejected(self):
        frappe.set_user(self.bidder_a_user)
        frappe.get_doc({
            "doctype": "Bid",
            "tender": self.tender.name,
            "bid_amount": 50000,
            "integrity_declaration": 1
        }).insert()

        dup_bid = frappe.get_doc({
            "doctype": "Bid",
            "tender": self.tender.name,
            "bid_amount": 48000,
            "integrity_declaration": 1
        })
        self.assertRaises(frappe.ValidationError, dup_bid.insert)

    def test_sealed_bid_permissions(self):
        frappe.set_user(self.bidder_a_user)
        bid = frappe.get_doc({
            "doctype": "Bid",
            "tender": self.tender.name,
            "bid_amount": 50000,
            "integrity_declaration": 1
        }).insert()

        # Officer cannot read before Bid Opening is submitted
        frappe.set_user(self.officer_user)
        self.assertFalse(frappe.has_permission("Bid", doc=bid, user=self.officer_user))
        self.assertEqual(len(frappe.get_list("Bid", filters={"tender": self.tender.name})), 0)

        # Bidder B cannot read Bidder A's bid
        frappe.set_user(self.bidder_b_user)
        self.assertFalse(frappe.has_permission("Bid", doc=bid, user=self.bidder_b_user))
        self.assertEqual(len(frappe.get_list("Bid", filters={"tender": self.tender.name})), 0)

    def test_opening_with_too_few_witnesses_fails(self):
        # Create policy requiring 3 witnesses and close the tender
        policy = frappe.get_doc({
            "doctype": "Procurement Policy",
            "organization": self.org.name,
            "min_opening_witnesses": 3
        }).insert(ignore_permissions=True)

        frappe.db.set_value("Tender", self.tender.name, "closing_datetime", add_days(now_datetime(), -1))
        frappe.set_user(self.officer_user)

        opening = frappe.get_doc({
            "doctype": "Bid Opening",
            "tender": self.tender.name,
            "witness": [{"witness_name": "Only One Witness", "designation": "Officer", "confirmed": 1}]
        })
        self.assertRaises(frappe.ValidationError, opening.insert)

    def test_draft_tender_not_accessible_on_portal(self):
        from bw_procurement.www.tender import get_context

        draft_tender = frappe.get_doc({
            "doctype": "Tender",
            "title": "Secret Draft Tender",
            "organization": self.org.name,
            "status": "Draft",
            "visibility": "Public",
            "description": "Draft tender description.",
            "categories": [{"category": self.category.name}],
            "closing_datetime": add_days(now_datetime(), 5),
            "currency": "BWP"
        }).insert(ignore_permissions=True)

        frappe.set_user("Guest")
        frappe.form_dict.name = draft_tender.name
        self.assertRaises(frappe.DoesNotExistError, get_context, frappe._dict())
