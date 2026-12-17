import unittest
import frappe


class TestPolicyPresets(unittest.TestCase):
    def test_public_preset_values_and_method_rules(self):
        frappe.set_user("Administrator")
        suffix = frappe.generate_hash(length=6)
        org = frappe.get_doc({
            "doctype": "Organization",
            "organization_name": f"Public Ministry {suffix}",
            "organization_type": "Government or public body",
            "policy_preset": "Public",
        }).insert(ignore_permissions=True)
        policy_name = org.approve()

        policy = frappe.get_doc("Procurement Policy", policy_name)
        self.assertEqual(policy.mode, "Public (act-aligned)")
        self.assertEqual(policy.min_bidding_period_days, 10)
        self.assertEqual(policy.min_evaluators, 3)
        self.assertEqual(policy.cooling_off_days, 10)
        self.assertEqual(float(policy.price_tolerance_percent), 15.0)
        self.assertEqual(policy.registration_required, 1)
        self.assertEqual(policy.sealed_bids_required, 1)
        self.assertEqual(policy.oversight_review_required, 1)
        self.assertEqual(policy.complaint_decision_days, 14)

        rules = {r.method: r.min_bidding_period_days for r in policy.method_rules}
        self.assertEqual(rules.get("Open domestic bidding"), 10)
        self.assertEqual(rules.get("Request for quotations"), 3)

    def test_private_preset_values(self):
        frappe.set_user("Administrator")
        suffix = frappe.generate_hash(length=6)
        org = frappe.get_doc({
            "doctype": "Organization",
            "organization_name": f"Private Corp {suffix}",
            "organization_type": "Private company",
            "policy_preset": "Private",
        }).insert(ignore_permissions=True)
        policy_name = org.approve()

        policy = frappe.get_doc("Procurement Policy", policy_name)
        self.assertEqual(policy.mode, "Private (simple)")
        self.assertEqual(float(policy.price_tolerance_percent), 0.0)
        self.assertEqual(policy.registration_required, 0)
        self.assertEqual(policy.sealed_bids_required, 0)
        self.assertEqual(policy.oversight_review_required, 0)
        self.assertEqual(len(policy.method_rules), 0)
