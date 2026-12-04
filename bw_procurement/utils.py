import frappe

def get_bidder_for_user(user=None):
    user = user or frappe.session.user
    if not user or user == "Guest":
        return None
    return frappe.db.get_value("Bidder User", {"user": user, "parenttype": "Bidder Profile"}, "parent")

def check_approval_limit(organization, action, amount, user=None):
    user = user or frappe.session.user
    if user == "Administrator":
        return True

    policy_name = frappe.db.get_value("Procurement Policy", {"organization": organization}, "name")
    if not policy_name:
        return True

    limits = frappe.get_all(
        "Approval Limit",
        filters={"parent": policy_name, "action": action},
        fields=["role", "max_value"]
    )
    if not limits:
        return True

    user_roles = set(frappe.get_roles(user))
    matching_limits = [l.max_value or 0 for l in limits if l.role in user_roles]
    if not matching_limits or max(matching_limits) < (amount or 0):
        frappe.throw(
            f"Your role approval limit does not cover {action} for amount {amount}.",
            frappe.PermissionError
        )
    return True
