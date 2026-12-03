import frappe

def bid_query_conditions(user=None):
    user = user or frappe.session.user
    roles = set(frappe.get_roles(user))
    if "Bidder" in roles and "Procurement Officer" not in roles:
        return f"`tabBid`.owner = {frappe.db.escape(user)}"
    return ("`tabBid`.tender in "
            "(select tender from `tabBid Opening` where docstatus = 1)")

def bid_has_permission(doc, user=None, ptype=None, **kwargs):
    if ptype == "create":
        return True
    user = user or frappe.session.user
    if doc.owner == user:
        return True
    if frappe.db.exists("Bid Opening", {"tender": doc.tender, "docstatus": 1}):
        return True
    return False
