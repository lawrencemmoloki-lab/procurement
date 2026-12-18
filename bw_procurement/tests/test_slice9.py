import importlib
import unittest
import frappe
from frappe.utils import add_days, now_datetime, nowdate

MINIMAL_PDF = (
    b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n"
    b"2 0 obj<</Type/Pages/Count 0/Kids[]>>endobj\n"
    b"xref\n0 3\n0000000000 65535 f \n0000000009 00000 n \n0000000052 00000 n \n"
    b"trailer<</Size 3/Root 1 0 R>>\nstartxref\n97\n%%EOF\n"
)

class TestSlice9BidderAndPerformance(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        frappe.set_user("Administrator")
        suffix = frappe.generate_hash(length=6)

        cls.cat_code = cls._ensure_category(f"S9-{suffix}")
        cls.org_pub = cls._make_org(f"Slice9 Ministry {suffix}", "Approved")
        cls.org_susp = cls._make_org(f"Slice9 Suspended {suffix}", "Approved")

        cls.officer = cls._make_user(f"s9_officer_{suffix}@example.com", "Procurement Officer", cls.org_pub.name)
        cls.bidder_1_user = cls._make_user(f"s9_b1_{suffix}@example.com", "Bidder")
        cls.bidder_2_user = cls._make_user(f"s9_b2_{suffix}@example.com", "Bidder")

        cls.bp_1 = cls._make_bidder(f"Vault Bidder One {suffix}", f"BW-S9-1-{suffix}", f"PPRA-S9-1-{suffix}", cls.bidder_1_user, cls.cat_code)
        cls.bp_2 = cls._make_bidder(f"Vault Bidder Two {suffix}", f"BW-S9-2-{suffix}", f"PPRA-S9-2-{suffix}", cls.bidder_2_user, cls.cat_code)

    def tearDown(self):
        frappe.set_user("Administrator")
        frappe.form_dict = frappe._dict()

    @staticmethod
    def _ensure_category(code):
        if frappe.db.exists("Category Code", code):
            return code
        return frappe.get_doc({"doctype": "Category Code", "code": code, "description": f"Cat {code}"}).insert(ignore_permissions=True, ignore_mandatory=True).name

    @staticmethod
    def _make_org(name, status):
        org = frappe.get_doc({
            "doctype": "Organization", "organization_name": name,
            "organization_type": "Government or public body", "policy_preset": "Public",
        }).insert(ignore_permissions=True)
        org.approve()
        if status != "Approved":
            org.db_set("status", status)
        return org

    @staticmethod
    def _make_user(email, role, org=None):
        if not frappe.db.exists("User", email):
            frappe.get_doc({
                "doctype": "User", "email": email, "first_name": email.split("@")[0],
                "send_welcome_email": 0, "roles": [{"role": role}],
            }).insert(ignore_permissions=True)
        if org and not frappe.db.exists("User Permission", {"user": email, "allow": "Organization", "for_value": org}):
            frappe.get_doc({"doctype": "User Permission", "user": email, "allow": "Organization", "for_value": org}).insert(ignore_permissions=True)
        return email

    @staticmethod
    def _make_bidder(company, reg, ppra, user_email, cat_code):
        bp = frappe.get_doc({
            "doctype": "Bidder Profile", "company_name": company, "registration_number": reg,
            "ppra_registartion_number": ppra, "ppra_expiry_date": add_days(nowdate(), 200),
            "citizenship_category": "100% Citizen", "status": "Verified",
            "categories": [{"category": cat_code}], "users": [{"user": user_email}],
        }).insert(ignore_permissions=True)
        bp.db_set("status", "Verified")
        return bp

    def _make_tender(self, org_name, title, status="Published", visibility="Public"):
        t = frappe.get_doc({
            "doctype": "Tender", "title": title, "organization": org_name,
            "method": "Open domestic bidding", "visibility": visibility,
            "description": title, "closing_datetime": add_days(now_datetime(), 12),
            "status": "Draft", "categories": [{"category": self.cat_code}],
        }).insert(ignore_permissions=True)
        if status != "Draft":
            t.db_set("status", status)
            t.db_set("published_on", now_datetime())
        return t

    def test_1_vault_attach_privacy_and_idempotent_expiry(self):
        frappe.set_user("Administrator")
        f_doc = frappe.get_doc({
            "doctype": "File", "file_name": f"tax_{frappe.generate_hash(length=5)}.pdf",
            "content": MINIMAL_PDF, "is_private": 0, "attached_to_doctype": "Bidder Profile", "attached_to_name": self.bp_1.name,
        }).insert(ignore_permissions=True)

        self.bp_1.reload()
        self.bp_1.append("documents", {
            "document_type": "Tax clearance",
            "file": f_doc.file_url,
            "expiry_date": add_days(nowdate(), 25),
        })
        self.bp_1.save(ignore_permissions=True)
        vault_row = self.bp_1.documents[-1]

        # File must be forced private & blocked from Bidder 2 and un-opened Officer
        f_doc.reload()
        self.assertEqual(f_doc.is_private, 1)
        self.assertFalse(frappe.has_permission("File", doc=f_doc, user=self.bidder_2_user))
        self.assertFalse(frappe.has_permission("File", doc=f_doc, user=self.officer))

        # Attach from vault in Bid.validate() copies file URL
        tender = self._make_tender(self.org_pub.name, "Vault Attachment Tender")
        frappe.set_user(self.bidder_1_user)
        bid = frappe.get_doc({
            "doctype": "Bid", "tender": tender.name, "bid_amount": 75000, "integrity_declaration": 1,
            "documents": [{"document_type": "Tax clearance", "vault_document": vault_row.name}],
        }).insert(ignore_permissions=True)
        self.assertEqual(bid.documents[0].file, f_doc.file_url)

        # Still hidden from Officer before Bid Opening, visible after Bid Opening
        self.assertFalse(frappe.has_permission("File", doc=f_doc, user=self.officer))
        frappe.set_user("Administrator")
        tender.db_set("closing_datetime", add_days(now_datetime(), -1))
        opening = frappe.get_doc({
            "doctype": "Bid Opening", "tender": tender.name,
            "witness": [{"witness_name": "Witness A", "designation": "Auditor", "confirmed": 1}],
        }).insert(ignore_permissions=True)
        opening.submit()
        self.assertTrue(frappe.has_permission("File", doc=f_doc, user=self.officer))

        # Idempotent daily expiry alert job
        from bw_procurement.tasks import check_vault_document_expiry
        check_vault_document_expiry()
        first_alert = frappe.db.get_value("Bidder Document", vault_row.name, "last_alerted_at")
        self.assertIsNotNone(first_alert)
        self.assertEqual(frappe.db.get_value("Bidder Document", vault_row.name, "status"), "Expiring")
        check_vault_document_expiry()
        second_alert = frappe.db.get_value("Bidder Document", vault_row.name, "last_alerted_at")
        self.assertEqual(str(first_alert), str(second_alert))

    def test_2_subscription_alerts_filtering_and_unsubscribe(self):
        frappe.set_user("Administrator")
        self.bp_1.reload()
        self.bp_1.append("alert_subscriptions", {"category": self.cat_code, "frequency": "Daily", "active": 1})
        self.bp_1.save(ignore_permissions=True)
        sub = self.bp_1.alert_subscriptions[-1]
        self.assertTrue(sub.unsubscribe_token)

        t_pub = self._make_tender(self.org_pub.name, "Alert Public Match", status="Published", visibility="Public")
        t_draft = self._make_tender(self.org_pub.name, "Alert Draft Hidden", status="Draft", visibility="Public")
        t_inv = self._make_tender(self.org_pub.name, "Alert Invite Hidden", status="Published", visibility="Invite only")
        t_susp = self._make_tender(self.org_susp.name, "Alert Suspended Hidden", status="Published", visibility="Public")
        self.org_susp.db_set("status", "Suspended")

        sent_emails = []
        orig_sendmail = frappe.sendmail
        frappe.sendmail = lambda **kw: sent_emails.append(kw)
        try:
            from bw_procurement.tasks import send_tender_subscription_alerts
            send_tender_subscription_alerts()
        finally:
            frappe.sendmail = orig_sendmail

        matching_msgs = [m["message"] for m in sent_emails if self.bidder_1_user in m.get("recipients", [])]
        self.assertTrue(matching_msgs)
        body = "\n".join(matching_msgs)
        self.assertIn(t_pub.title, body)
        self.assertNotIn(t_draft.title, body)
        self.assertNotIn(t_inv.title, body)
        self.assertNotIn(t_susp.title, body)
        self.assertNotIn("75000", body)

        # One-click unsubscribe
        from bw_procurement.www import unsubscribe
        ctx = frappe._dict()
        frappe.form_dict = frappe._dict(token=sub.unsubscribe_token)
        unsubscribe.get_context(ctx)
        self.assertTrue(ctx.unsubscribed)
        self.assertEqual(frappe.db.get_value("Bidder Alert Subscription", sub.name, "active"), 0)

    def test_3_my_bids_dashboard_two_bidder_isolation(self):
        frappe.set_user("Administrator")
        tender = self._make_tender(self.org_pub.name, "Dashboard Isolation Tender")
        frappe.set_user(self.bidder_1_user)
        frappe.get_doc({"doctype": "Bid", "tender": tender.name, "bid_amount": 88888, "integrity_declaration": 1}).insert(ignore_permissions=True)

        frappe.set_user(self.bidder_2_user)
        my_bids_mod = importlib.import_module("bw_procurement.www.my-bids")
        ctx = frappe._dict()
        my_bids_mod.get_context(ctx)
        self.assertEqual(ctx.bidder.name, self.bp_2.name)
        b2_tenders = [b.tender for b in ctx.active_bids]
        self.assertNotIn(tender.name, b2_tenders)
