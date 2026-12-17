import frappe
from frappe.model.document import Document
from bw_procurement.policy_presets import apply_preset


class Organization(Document):
    @frappe.whitelist()
    def approve(self):
        if "System Manager" not in frappe.get_roles():
            frappe.throw("Only a System Manager can approve an Organization.", frappe.PermissionError)

        self.status = "Approved"
        self.save(ignore_permissions=True)

        preset_mode = getattr(self, "policy_preset", None) or "Public"
        mode_label = "Public (act-aligned)" if preset_mode in ("Public", "Public (act-aligned)") else "Private (simple)"
        existing_policy = frappe.db.get_value("Procurement Policy", {"organization": self.name}, "name")

        if not existing_policy:
            policy = frappe.get_doc(
                {
                    "doctype": "Procurement Policy",
                    "policy_name": f"{self.organization_name} - {mode_label}",
                    "organization": self.name,
                    "mode": mode_label,
                }
            )
            apply_preset(policy, preset_mode)
            policy.insert(ignore_permissions=True)
        else:
            policy = frappe.get_doc("Procurement Policy", existing_policy)
            apply_preset(policy, preset_mode)
            policy.save(ignore_permissions=True)

        return policy.name
