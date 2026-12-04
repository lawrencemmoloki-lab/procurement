import frappe

def get_bidder_for_user(user=None):
    user = user or frappe.session.user
    if not user or user == "Guest":
        return None
    return frappe.db.get_value("Bidder User", {"user": user, "parenttype": "Bidder Profile"}, "parent")
