import json
import unittest
import frappe

class TestDataIsolation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        frappe.set_user("Administrator")
        suffix = frappe.generate_hash(length=6)

        cls.cat_code = cls._ensure_category(f"CAT-{suffix}")
        cls.org_a = cls._make_org(f"Org Alpha {suffix}")
        cls.org_b = cls._make_org(f"Org Beta {suffix}")

        cls.officer_a = cls._make_user(f"officer_a_{suffix}@example.com", "Procurement Officer", cls.org_a.name)
        cls.officer_b = cls._make_user(f"officer_b_{suffix}@example.com", "Procurement Officer", cls.org_b.name)
        cls.bidder_1 = cls._make_user(f"bidder_1_{suffix}@example.com", "Bidder")
        cls.bidder_2 = cls._make_user(f"bidder_2_{suffix}@example.com", "Bidder")

    @classmethod
    def tearDownClass(cls):
        frappe.set_user("Administrator")
        super().tearDownClass()

    def tearDown(self):
        frappe.set_user("Administrator")
        frappe.form_dict = frappe._dict()

    @staticmethod
    def _ensure_category(code):
        if frappe.db.exists("Category Code", code):
            return code
        doc = frappe.get_doc({
            "doctype": "Category Code",
            "code": code,
            "description": f"Test Category {code}",
        })
        doc.insert(ignore_permissions=True, ignore_mandatory=True)
        return doc.name

    @staticmethod
    def _make_org(name):
        org = frappe.get_doc({
            "doctype": "Organization",
            "organization_name": name,
            "organization_type": "Government or public body",
            "policy_preset": "Public",
        }).insert(ignore_permissions=True)
        org.approve()
        return org

    @staticmethod
    def _make_user(email, role, org=None):
        if not frappe.db.exists("User", email):
            prev_flag = frappe.flags.in_import
            frappe.flags.in_import = True
            try:
                frappe.get_doc({
                    "doctype": "User",
                    "email": email,
                    "first_name": email.split("@")[0],
                    "send_welcome_email": 0,
                    "roles": [{"role": role}],
                }).insert(ignore_permissions=True)
            finally:
                frappe.flags.in_import = prev_flag
        if org and not frappe.db.exists("User Permission", {"user": email, "allow": "Organization", "for_value": org}):
            frappe.get_doc({
                "doctype": "User Permission",
                "user": email,
                "allow": "Organization",
                "for_value": org,
            }).insert(ignore_permissions=True)
        return email

    def _make_tender(self, org_name, title, status="Published"):
        tender = frappe.get_doc({
            "doctype": "Tender",
            "title": title,
            "organization": org_name,
            "method": "Open domestic bidding",
            "visibility": "Public",
            "description": f"Specification for {title}",
            "closing_datetime": frappe.utils.add_days(frappe.utils.now_datetime(), 15),
            "status": "Draft",
            "categories": [{"category": self.cat_code}],
        }).insert(ignore_permissions=True)
        if status != "Draft":
            tender.db_set("status", status)
            tender.db_set("published_on", frappe.utils.now_datetime())
        return tender

    def test_cross_org_read_and_insert_isolation(self):
        self._make_tender(self.org_b.name, "Org B Confidential Tender")

        frappe.set_user(self.officer_a)
        for dt in ("Tender", "Procurement Requisition", "Award Decision", "Complaint", "Procurement Contract"):
            meta = frappe.get_meta(dt)
            if meta.has_field("organization"):
                rows = frappe.get_list(dt, filters={"organization": self.org_b.name})
                self.assertEqual(rows, [], f"Officer A leaked {dt} from Org B")

        spoof = frappe.get_doc({
            "doctype": "Tender",
            "title": "Spoofed Org B Tender",
            "organization": self.org_b.name,
            "method": "Open domestic bidding",
            "visibility": "Public",
            "description": "Unauthorized tender",
            "closing_datetime": frappe.utils.add_days(frappe.utils.now_datetime(), 15),
            "categories": [{"category": self.cat_code}],
        })
        self.assertRaises(frappe.PermissionError, spoof.insert)

    def test_suspended_org_hidden_from_portal(self):
        tender_b = self._make_tender(self.org_b.name, "Suspended Org Tender", status="Published")
        self.org_b.db_set("status", "Suspended")
        try:
            frappe.set_user("Guest")
            from bw_procurement.www.tenders import index as tenders_page
            ctx = frappe._dict()
            tenders_page.get_context(ctx)
            visible_names = [t.get("name") for t in ctx.get("tenders", [])]
            self.assertNotIn(tender_b.name, visible_names)

            from bw_procurement.www import tender as tender_detail
            detail_ctx = frappe._dict()
            frappe.form_dict = frappe._dict(name=tender_b.name)
            with self.assertRaises(frappe.DoesNotExistError):
                tender_detail.get_context(detail_ctx)
        finally:
            frappe.set_user("Administrator")
            self.org_b.db_set("status", "Approved")

    def test_bidder_isolation_across_bid_debrief_complaint(self):
        tender_a = self._make_tender(self.org_a.name, "Open Tender for Bidder Isolation")
        suffix = frappe.generate_hash(length=5)
        bp_1 = frappe.get_doc({
            "doctype": "Bidder Profile",
            "company_name": f"Bidder One Ltd {suffix}",
            "registration_number": f"BW-{suffix}",
            "ppra_registartion_number": f"PPRA-{suffix}",
            "ppra_expiry_date": frappe.utils.add_days(frappe.utils.nowdate(), 180),
            "citizenship_category": "100% Citizen",
            "status": "Verified",
            "categories": [{"category": self.cat_code}],
            "users": [{"user": self.bidder_1}],
        }).insert(ignore_permissions=True)
        bp_1.db_set("status", "Verified")

        frappe.set_user(self.bidder_1)
        bid = frappe.get_doc({
            "doctype": "Bid",
            "tender": tender_a.name,
            "bid_amount": 50000,
            "integrity_declaration": 1,
        })
        bid.insert(ignore_permissions=True)

        # Seed a submitted Award Decision with active cooling-off window (required by Debrief Request & Complaint)
        frappe.set_user("Administrator")
        award = frappe.new_doc("Award Decision")
        award.tender = tender_a.name
        award.organization = self.org_a.name
        award.recommended_bid = bid.name
        award.recommended_bidder = bp_1.name
        award.award_amount = 50000
        award.cooling_off_end = frappe.utils.add_days(frappe.utils.today(), 10)
        award.docstatus = 1
        award.db_insert()

        frappe.set_user(self.bidder_1)
        frappe.get_doc({
            "doctype": "Debrief Request",
            "tender": tender_a.name,
            "bid": bid.name,
        }).insert(ignore_permissions=True, ignore_mandatory=True)

        frappe.get_doc({
            "doctype": "Complaint",
            "tender": tender_a.name,
            "complainant": bp_1.name,
            "grounds": "Procedural review request",
        }).insert(ignore_permissions=True)

        frappe.set_user(self.bidder_2)
        for dt in ("Bid", "Debrief Request", "Complaint"):
            self.assertEqual(frappe.get_list(dt), [], f"Bidder 2 should not see Bidder 1 {dt}")

    def test_notification_templates_have_no_leaks(self):
        fixtures = json.load(open(
            "/home/apjakal/frappe-env/frappe-bench/apps/bw_procurement/bw_procurement/fixtures/notification.json"
        ))
        forbidden = ("bid_amount", "total_amount", "quoted_amount", "winning_bidder", "bidder_name")
        for notif in fixtures:
            body = f"{notif.get('subject', '')} {notif.get('message', '')}"
            for token in forbidden:
                self.assertNotIn(token, body, f"Notification {notif.get('name')} leaks {token}")

    def test_scheduler_jobs_are_idempotent(self):
        from bw_procurement import hooks
        events = getattr(hooks, "scheduler_events", {})
        methods = []
        for group in events.values():
            if isinstance(group, list):
                methods.extend(group)
            elif isinstance(group, dict):
                for sublist in group.values():
                    methods.extend(sublist)
        for dotted in methods:
            fn = frappe.get_attr(dotted)
            fn()
            count_first = frappe.db.count("Notification Log")
            fn()
            count_second = frappe.db.count("Notification Log")
            self.assertEqual(count_first, count_second, f"Scheduler job {dotted} duplicated notifications on second run")
