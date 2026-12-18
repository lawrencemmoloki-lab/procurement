import unittest
import frappe
from frappe.utils import add_days, now_datetime, nowdate, today

class TestSlice10DualEnvelopeQCBSAndFramework(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        frappe.set_user("Administrator")
        suffix = frappe.generate_hash(length=6)

        cls.cat_code = cls._ensure_category(f"S10-{suffix}")
        cls.org = cls._make_org(f"Slice10 Services Org {suffix}")
        cls.officer = cls._make_user(f"s10_officer_{suffix}@example.com", "Procurement Officer", cls.org.name)
        cls.evaluator = cls._make_user(f"s10_eval_{suffix}@example.com", "Evaluator", cls.org.name)
        cls.ao = cls._make_user(f"s10_ao_{suffix}@example.com", "Accounting Officer", cls.org.name)
        cls.b1_user = cls._make_user(f"s10_b1_{suffix}@example.com", "Bidder")
        cls.b2_user = cls._make_user(f"s10_b2_{suffix}@example.com", "Bidder")
        cls.b3_user = cls._make_user(f"s10_b3_{suffix}@example.com", "Bidder")

        cls.bp1 = cls._make_bidder(f"QCBS Alpha {suffix}", f"BW-10A-{suffix}", f"PPRA-10A-{suffix}", cls.b1_user, cls.cat_code)
        cls.bp2 = cls._make_bidder(f"QCBS Beta {suffix}", f"BW-10B-{suffix}", f"PPRA-10B-{suffix}", cls.b2_user, cls.cat_code)
        cls.bp3 = cls._make_bidder(f"QCBS Gamma {suffix}", f"BW-10C-{suffix}", f"PPRA-10C-{suffix}", cls.b3_user, cls.cat_code)

    def tearDown(self):
        frappe.set_user("Administrator")

    @staticmethod
    def _ensure_category(code):
        if frappe.db.exists("Category Code", code):
            return code
        return frappe.get_doc({"doctype": "Category Code", "code": code, "description": f"Cat {code}"}).insert(ignore_permissions=True, ignore_mandatory=True).name

    @staticmethod
    def _make_org(name):
        org = frappe.get_doc({
            "doctype": "Organization", "organization_name": name,
            "organization_type": "Government or public body", "policy_preset": "Public",
        }).insert(ignore_permissions=True)
        org.approve()
        pol = frappe.db.get_value("Procurement Policy", {"organization": org.name}, "name")
        if pol:
            frappe.db.set_value("Procurement Policy", pol, {"require_requisition": 0, "min_opening_witnesses": 1, "min_evaluators": 1})
        return org

    @staticmethod
    def _make_user(email, role, org=None):
        if not frappe.db.exists("User", email):
            frappe.get_doc({"doctype": "User", "email": email, "first_name": email.split("@")[0], "send_welcome_email": 0, "roles": [{"role": role}]}).insert(ignore_permissions=True)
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

    def test_1_qcbs_weights_and_criteria_validation(self):
        # Cost weight > 30 rejected
        t_bad_w = frappe.get_doc({
            "doctype": "Tender", "title": "Bad Cost Weight Tender", "organization": self.org.name,
            "submission_method": "Dual envelope", "evaluation_method": "Quality and cost based",
            "min_technical_score": 70, "cost_weight": 31,
            "description": "Test", "closing_datetime": add_days(now_datetime(), 15),
            "categories": [{"category": self.cat_code}],
            "criteria": [{"criterion": "Methodology", "weight": 100, "max_mark": 100}],
        })
        self.assertRaises(frappe.ValidationError, t_bad_w.insert)

        # Criteria weights != 100 rejected
        t_bad_c = frappe.get_doc({
            "doctype": "Tender", "title": "Bad Criteria Sum Tender", "organization": self.org.name,
            "submission_method": "Dual envelope", "evaluation_method": "Quality and cost based",
            "min_technical_score": 70, "cost_weight": 20,
            "description": "Test", "closing_datetime": add_days(now_datetime(), 15),
            "categories": [{"category": self.cat_code}],
            "criteria": [{"criterion": "Methodology", "weight": 60, "max_mark": 100}],
        })
        self.assertRaises(frappe.ValidationError, t_bad_c.insert)

    def test_2_dual_envelope_two_seals_and_qcbs_math(self):
        tender = frappe.get_doc({
            "doctype": "Tender", "title": "QCBS Advisory Services", "organization": self.org.name,
            "submission_method": "Dual envelope", "evaluation_method": "Quality and cost based",
            "min_technical_score": 70, "cost_weight": 20,
            "description": "Advisory services", "closing_datetime": add_days(now_datetime(), 15),
            "categories": [{"category": self.cat_code}],
            "criteria": [
                {"criterion": "Methodology", "weight": 50, "max_mark": 100},
                {"criterion": "Experience", "weight": 50, "max_mark": 100},
            ],
        }).insert(ignore_permissions=True)
        tender.publish()

        # Submit 3 bids matching hand-worked SCORING.md example
        frappe.set_user(self.b1_user)
        bid_a = frappe.get_doc({"doctype": "Bid", "tender": tender.name, "financial_amount": 500000, "fx_rate": 1.0, "integrity_declaration": 1}).insert(ignore_permissions=True)

        frappe.set_user(self.b2_user)
        bid_b = frappe.get_doc({"doctype": "Bid", "tender": tender.name, "financial_amount": 30000, "fx_rate": 13.333333, "fx_source": "Bank of Botswana", "integrity_declaration": 1}).insert(ignore_permissions=True)

        frappe.set_user(self.b3_user)
        bid_c = frappe.get_doc({"doctype": "Bid", "tender": tender.name, "financial_amount": 350000, "fx_rate": 1.0, "integrity_declaration": 1}).insert(ignore_permissions=True)

        # Close tender & submit Technical Opening (Form H)
        frappe.set_user("Administrator")
        tender.db_set("closing_datetime", add_days(now_datetime(), -1))
        tech_open = frappe.get_doc({
            "doctype": "Bid Opening", "tender": tender.name, "stage": "Technical",
            "witness": [{"witness_name": "Witness T", "designation": "Auditor", "confirmed": 1}],
        }).insert(ignore_permissions=True)
        tech_open.submit()
        for row in tech_open.bids:
            self.assertEqual(row.amount, 0)

        # Verify financial_amount is STILL hidden from Officer after Technical Opening
        frappe.set_user(self.officer)
        from bw_procurement.permissions import get_sanitized_bid
        sanitized = get_sanitized_bid(bid_a.name)
        self.assertIsNone(sanitized.get("financial_amount"))

        # Financial Opening blocked before AO approval of technical report
        frappe.set_user("Administrator")
        fin_open_early = frappe.get_doc({
            "doctype": "Bid Opening", "tender": tender.name, "stage": "Financial",
            "witness": [{"witness_name": "Witness F", "designation": "Auditor", "confirmed": 1}],
        })
        self.assertRaises(frappe.ValidationError, fin_open_early.insert)

        # Technical evaluation: Bidder A = 84, Bidder B = 75, Bidder C = 65 (eliminated)
        te = frappe.get_doc({
            "doctype": "Tender Evaluation", "tender": tender.name,
            "members": [{"user": self.evaluator, "role": "Chair", "declaration_signed": 1}],
        }).insert(ignore_permissions=True)

        frappe.set_user(self.evaluator)
        for b_doc, m1, m2 in [(bid_a, 84, 84), (bid_b, 75, 75), (bid_c, 65, 65)]:
            frappe.get_doc({
                "doctype": "Evaluation Sheet", "tender_evaluation": te.name, "bid": b_doc.name,
                "remarks": "Evaluated" if m1 < 70 else "",
                "scores": [
                    {"criterion": "Methodology", "mark": m1},
                    {"criterion": "Experience", "mark": m2},
                ],
            }).insert(ignore_permissions=True)

        frappe.set_user("Administrator")
        rep = frappe.get_doc({"doctype": "Evaluation Report", "tender_evaluation": te.name}).insert(ignore_permissions=True)
        rep.generate_results()
        rep.save(ignore_permissions=True)
        rep.submit()

        # Bidder C eliminated & financial envelope marked returned unopened
        self.assertEqual(frappe.db.get_value("Bid", bid_c.name, "financial_returned"), 1)

        # AO approves technical report with 5-day notice rule
        frappe.set_user(self.ao)
        self.assertRaises(frappe.ValidationError, rep.approve_technical, add_days(today(), 2))
        rep.approve_technical(add_days(today(), 5))

        # Financial Opening blocked before notice date, succeeds on/after notice date
        frappe.set_user("Administrator")
        fin_open = frappe.get_doc({
            "doctype": "Bid Opening", "tender": tender.name, "stage": "Financial",
            "witness": [{"witness_name": "Witness F", "designation": "Auditor", "confirmed": 1}],
        })
        self.assertRaises(frappe.ValidationError, fin_open.insert)

        rep.db_set("financial_opening_date", today())
        fin_open.insert(ignore_permissions=True)
        fin_open.submit()
        # Only 2 qualified bids opened financially (Bidder C envelope returned unopened)

        self.assertEqual(len(fin_open.bids), 2)

        # Re-run QCBS scoring after Financial Opening: Bidder A = 83.20 (Winner), Bidder B = 80.00
        rep.generate_results()
        self.assertEqual(rep.recommended_bid, bid_a.name)
        self.assertEqual(frappe.db.get_value("Bid", bid_a.name, "total_score"), 83.2)
        self.assertEqual(frappe.db.get_value("Bid", bid_b.name, "total_score"), 80.0)

    def test_3_payment_certificate_and_framework_call_off_caps(self):
        award = frappe.new_doc("Award Decision")
        award.tender = f"TND-CERT-{frappe.generate_hash(length=6)}"
        award.decision = "Award"
        award.cooling_off_end = add_days(today(), -2)
        award.docstatus = 1
        award.db_insert()

        contract = frappe.new_doc("Procurement Contract")
        contract.award = award.name
        contract.bidder = self.bp1.name
        contract.contract_value = 100000
        contract.contract_type = "Measured works"
        contract.db_insert()

        cert1 = frappe.get_doc({
            "doctype": "Payment Certificate", "contract": contract.name,
            "deliverable": "Milestone 1", "deliverable_value": 60000, "amount": 60000,
            "certified_by": self.officer, "certified_on": today(),
        }).insert(ignore_permissions=True)
        cert1.submit()
        self.assertEqual(str(cert1.due_date), str(add_days(today(), 30)))

        cert2 = frappe.get_doc({
            "doctype": "Payment Certificate", "contract": contract.name,
            "deliverable": "Milestone 2", "deliverable_value": 50000, "amount": 50000,
            "certified_by": self.officer, "certified_on": today(),
        })
        self.assertRaises(frappe.ValidationError, cert2.insert)

        if not frappe.db.exists("Item Group", "All Item Groups"):
            frappe.get_doc({"doctype": "Item Group", "item_group_name": "All Item Groups", "is_group": 1}).insert(ignore_permissions=True)
        if not frappe.db.exists("UOM", "Nos"):
            frappe.get_doc({"doctype": "UOM", "uom_name": "Nos"}).insert(ignore_permissions=True)
        item_code = f"FW-ITEM-{frappe.generate_hash(length=5)}"
        frappe.get_doc({"doctype": "Item", "item_code": item_code, "item_name": item_code, "item_group": "All Item Groups", "stock_uom": "Nos", "is_stock_item": 0}).insert(ignore_permissions=True)
        sup = frappe.get_doc({"doctype": "Supplier", "supplier_name": f"FW Sup {frappe.generate_hash(length=5)}"}).insert(ignore_permissions=True)

        fw = frappe.get_doc({
            "doctype": "Framework Agreement", "organization": self.org.name, "supplier": sup.name,
            "valid_from": add_days(today(), -5), "valid_upto": add_days(today(), 90),
            "max_value": 10000, "items": [{"item": item_code, "unit_price": 1000}],
        }).insert(ignore_permissions=True)
        fw.submit()

        co1 = frappe.get_doc({
            "doctype": "Call-Off Order", "framework": fw.name, "order_date": today(),
            "items": [{"item": item_code, "qty": 8}],
        }).insert(ignore_permissions=True)
        co1.submit()
        fw.reload()
        self.assertEqual(fw.utilized_value, 8000)

        co2 = frappe.get_doc({
            "doctype": "Call-Off Order", "framework": fw.name, "order_date": today(),
            "items": [{"item": item_code, "qty": 3}],
        })
        self.assertRaises(frappe.ValidationError, co2.insert)
