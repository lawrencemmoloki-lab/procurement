import unittest
import frappe
from frappe.utils import add_days, get_datetime, now_datetime

from bw_procurement.www.tender import get_context as get_tender_context


class TestMultiTenantAndCompliance(unittest.TestCase):
    def setUp(self):
        frappe.set_user("Administrator")
        self.suffix = frappe.generate_hash(length=6)

        # Create Approved Organization A & Policy
        self.org_a = frappe.get_doc({
            "doctype": "Organization",
            "organization_name": f"Org Alpha {self.suffix}",
            "status": "Approved",
        }).insert(ignore_permissions=True)

        if not frappe.db.exists("Procurement Policy", {"organization": self.org_a.name}):
            frappe.get_doc({
                "doctype": "Procurement Policy",
                "organization": self.org_a.name,
                "min_bidding_period_days": 7,
                "registration_required": 0,
                "require_requisition": 0,
            }).insert(ignore_permissions=True)

        # Create Organization B
        self.org_b = frappe.get_doc({
            "doctype": "Organization",
            "organization_name": f"Org Beta {self.suffix}",
            "status": "Approved",
        }).insert(ignore_permissions=True)

        # Create Bidder User & Verified Bidder Profile
        self.bidder_email = f"bidder_{self.suffix}@example.com"
        user = frappe.get_doc({
            "doctype": "User",
            "email": self.bidder_email,
            "first_name": "Test",
            "last_name": "Bidder",
            "enabled": 1,
            "send_welcome_email": 0,
        })
        user.append("roles", {"role": "Bidder"})
        user.insert(ignore_permissions=True)

        self.bidder = frappe.get_doc({
            "doctype": "Bidder Profile",
            "company_name": f"Alpha Supplies {self.suffix}",
            "registration_number": f"REG-{frappe.generate_hash(length=6)}",
            "status": "Verified",
            "ppra_registration_number": f"PPRA-{self.suffix}",
            "ppra_expiry_date": add_days(now_datetime(), 90).date(),
        })
        self.bidder.append("users", {"user": self.bidder_email})
        self.bidder.insert(ignore_permissions=True)
        frappe.db.set_value("Bidder Profile", self.bidder.name, "status", "Verified")

        cat_meta = frappe.get_meta("Category Code")
        cat_data = {"doctype": "Category Code"}
        for df in cat_meta.fields:
            if df.reqd and df.fieldtype in ("Data", "Small Text"):
                cat_data[df.fieldname] = f"CAT-{self.suffix}"
        self.category = frappe.get_doc(cat_data).insert(ignore_permissions=True)
        self.bidder.reload()
        self.bidder.append("categories", {"category": self.category.name})
        self.bidder.save(ignore_permissions=True)
        frappe.db.set_value("Bidder Profile", self.bidder.name, "status", "Verified")

    def tearDown(self):
        frappe.set_user("Administrator")
        frappe.db.rollback()

    def test_unapproved_org_blocked_from_tender_creation(self):
        pending_org = frappe.get_doc({
            "doctype": "Organization",
            "organization_name": f"Pending Org {self.suffix}",
            "status": "Pending approval",
        }).insert(ignore_permissions=True)

        tender = frappe.get_doc({
            "doctype": "Tender",
            "title": f"Blocked Tender {self.suffix}",
            "organization": pending_org.name,
            "method": "Open domestic bidding",
            "closing_datetime": add_days(now_datetime(), 14),
        })
        self.assertRaises(frappe.ValidationError, tender.insert)

    def test_anonymous_clarifications_on_portal(self):
        tender = frappe.get_doc({
            "doctype": "Tender",
            "title": f"QA Tender {self.suffix}",
            "description": "Test tender scope and technical specifications.",
            "categories": [{"category": self.category.name}],
            "organization": self.org_a.name,
            "method": "Open domestic bidding",
            "status": "Published",
            "published_on": now_datetime(),
            "closing_datetime": add_days(now_datetime(), 14),
        }).insert(ignore_permissions=True)

        frappe.get_doc({
            "doctype": "Tender Clarification",
            "tender": tender.name,
            "bidder": self.bidder.name,
            "question": "What is the warranty period?",
            "answer": "Minimum 24 months onsite warranty.",
            "status": "Answered",
            "share_with_all": 1,
            "answered_on": now_datetime(),
        }).insert(ignore_permissions=True)

        frappe.form_dict.name = tender.name
        ctx = frappe._dict()
        get_tender_context(ctx)

        self.assertEqual(len(ctx.clarifications), 1)
        self.assertNotIn("bidder", ctx.clarifications[0])
        self.assertEqual(ctx.clarifications[0]["answer"], "Minimum 24 months onsite warranty.")

    def test_addendum_extends_closing_datetime(self):
        orig_closing = get_datetime(add_days(now_datetime(), 10))
        new_closing = get_datetime(add_days(now_datetime(), 20))

        tender = frappe.get_doc({
            "doctype": "Tender",
            "title": f"Addendum Tender {self.suffix}",
            "description": "Test tender scope and technical specifications.",
            "categories": [{"category": self.category.name}],
            "organization": self.org_a.name,
            "method": "Open domestic bidding",
            "status": "Published",
            "published_on": now_datetime(),
            "closing_datetime": orig_closing,
        }).insert(ignore_permissions=True)

        addendum = frappe.get_doc({
            "doctype": "Tender Addendum",
            "tender": tender.name,
            "changes": "Extended submission deadline by 10 days.",
            "new_closing_datetime": new_closing,
        }).insert(ignore_permissions=True)
        addendum.submit()

        tender.reload()
        self.assertEqual(get_datetime(tender.closing_datetime), new_closing)

    def test_invite_only_requires_accepted_response(self):
        tender = frappe.get_doc({
            "doctype": "Tender",
            "title": f"Invite Tender {self.suffix}",
            "description": "Test tender scope and technical specifications.",
            "categories": [{"category": self.category.name}],
            "organization": self.org_a.name,
            "method": "Open domestic bidding",
            "visibility": "Invite only",
            "status": "Published",
            "published_on": now_datetime(),
            "closing_datetime": add_days(now_datetime(), 14),
        })
        tender.append("invited_bidders", {"bidder": self.bidder.name, "response": "Pending"})
        tender.insert(ignore_permissions=True)

        frappe.set_user(self.bidder_email)
        bid = frappe.get_doc({
            "doctype": "Bid",
            "tender": tender.name,
            "bid_amount": 50000,
            "validity_days": 60,
            "integrity_declaration": 1,
        })
        # Should fail while response is Pending
        self.assertRaises(frappe.ValidationError, bid.insert)

        # Accept invitation and retry
        frappe.set_user("Administrator")
        frappe.db.set_value("Tender Invitee", {"parent": tender.name, "bidder": self.bidder.name}, "response", "Accepted")

        frappe.set_user(self.bidder_email)
        bid.insert()
        self.assertEqual(bid.status, "Submitted")

    def test_zero_leak_notification_templates(self):
        notifications = frappe.get_all(
            "Notification",
            filters={"module": "Tendering"},
            fields=["name", "subject", "message"],
        )
        forbidden_tokens = ["bid_amount", "award_amount", "winning_bidder", "complaint"]
        for notif in notifications:
            combined = f"{notif.subject} {notif.message}".lower()
            for token in forbidden_tokens:
                self.assertNotIn(
                    token,
                    combined,
                    f"Notification '{notif.name}' leaked forbidden field/token '{token}'",
                )
