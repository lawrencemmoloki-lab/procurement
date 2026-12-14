import frappe
from frappe.model.document import Document

class Organization(Document):
    def before_insert(self):
        if not (self.status and (frappe.session.user == 'Administrator' or 'System Manager' in frappe.get_roles())):
            self.status = 'Pending approval'
        self.created_by_user = frappe.session.user
        if not any(m.user == frappe.session.user for m in self.get("members", [])):
            self.append("members", {"user": frappe.session.user, "role": "Organization Admin", "active": 1})

    def after_insert(self):
        creator = self.created_by_user or frappe.session.user
        if creator and creator != "Guest":
            frappe.get_doc("User", creator).add_roles("Organization Admin")
            self._ensure_user_permission(creator)

        sys_admins = frappe.get_all("Has Role", filters={"role": "System Manager", "parenttype": "User"}, pluck="parent")
        for admin in set(sys_admins):
            if admin != "Administrator":
                frappe.get_doc({
                    "doctype": "Notification Log",
                    "for_user": admin,
                    "subject": f"New Organization Pending Approval: {self.organization_name}",
                    "type": "Alert",
                    "document_type": "Organization",
                    "document_name": self.name
                }).insert(ignore_permissions=True)

    def validate(self):
        if not self.is_new():
            old_doc = self.get_doc_before_save()
            if old_doc:
                old_members = [(m.user, m.role, m.active) for m in old_doc.get("members", [])]
                new_members = [(m.user, m.role, m.active) for m in self.get("members", [])]
                if old_members != new_members:
                    roles = set(frappe.get_roles())
                    if "System Manager" not in roles and "Organization Admin" not in roles and frappe.session.user != "Administrator":
                        frappe.throw("Only Organization Admin or System Manager may edit Organization Members.", frappe.PermissionError)

        active_admins = [m for m in self.get("members", []) if m.role == "Organization Admin" and m.active]
        if self.get("members") and not active_admins:
            frappe.throw("An organization cannot remove or deactivate its last Organization Admin.")

    def on_update(self):
        old_doc = self.get_doc_before_save()
        old_map = {(m.user, m.role): m.active for m in (old_doc.get("members", []) if old_doc else [])}
        new_map = {(m.user, m.role): m.active for m in self.get("members", [])}

        # Remove roles/permissions for deactivated or deleted members
        for (user, role), was_active in old_map.items():
            if was_active and not new_map.get((user, role)):
                user_doc = frappe.get_doc("User", user)
                user_doc.remove_roles(role)
                if not any(u == user and act for (u, _), act in new_map.items()):
                    frappe.db.delete("User Permission", {"user": user, "allow": "Organization", "for_value": self.name})

        # Add roles/permissions for active members
        for (user, role), is_active in new_map.items():
            if is_active:
                frappe.get_doc("User", user).add_roles(role)
                self._ensure_user_permission(user)

    def _ensure_user_permission(self, user):
        if not frappe.db.exists("User Permission", {"user": user, "allow": "Organization", "for_value": self.name}):
            frappe.get_doc({
                "doctype": "User Permission",
                "user": user,
                "allow": "Organization",
                "for_value": self.name,
                "apply_to_all_doctypes": 1
            }).insert(ignore_permissions=True)

    @frappe.whitelist()
    def approve(self):
        if "System Manager" not in frappe.get_roles() and frappe.session.user != "Administrator":
            frappe.throw("Only System Manager can approve organizations.", frappe.PermissionError)

        self.status = "Approved"
        self.save(ignore_permissions=True)

        if not frappe.db.exists("Procurement Policy", {"organization": self.name}):
            is_public = (self.policy_preset or "Public") == "Public"
            frappe.get_doc({
                "doctype": "Procurement Policy",
                "organization": self.name,
                "require_requisition": 1 if is_public else 0,
                "require_funds_confirmation": 1 if is_public else 0,
                "price_tolerance_percent": 15.0 if is_public else 0.0,
                "min_opening_witnesses": 3 if is_public else 1,
                "min_evaluators": 3 if is_public else 1,
                "cooling_off_days": 10 if is_public else 0,
                "complaint_decision_days": 20
            }).insert(ignore_permissions=True)

        admins = [m.user for m in self.get("members", []) if m.role == "Organization Admin" and m.active]
        if admins:
            try:
                frappe.sendmail(
                    recipients=admins,
                    subject=f"Organization Approved: {self.organization_name}",
                    message=f"Your organization <b>{self.organization_name}</b> has been approved with the <b>{self.policy_preset}</b> procurement policy preset."
                )
            except frappe.OutgoingEmailError:
                pass
        return True

    @frappe.whitelist()
    def invite_user(self, email, full_name, role):
        if "System Manager" not in frappe.get_roles() and "Organization Admin" not in frappe.get_roles():
            frappe.throw("Not permitted to invite users.", frappe.PermissionError)

        if not frappe.db.exists("User", email):
            u = frappe.get_doc({
                "doctype": "User",
                "email": email,
                "first_name": full_name or email.split("@")[0],
                "enabled": 1,
                "send_welcome_email": 1
            })
            try:
                u.insert(ignore_permissions=True)
            except frappe.OutgoingEmailError:
                pass

        self.append("members", {"user": email, "role": role, "active": 1})
        self.save(ignore_permissions=True)
        return email
