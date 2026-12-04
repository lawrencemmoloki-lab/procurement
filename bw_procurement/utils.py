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

def get_matching_bidder_emails(tender_name):
    """Return emails of Verified bidders matching tender categories with notify_new_tenders == 1."""
    tender_cats = frappe.get_all(
        "Tender Category",
        filters={"parenttype": "Tender", "parent": tender_name},
        pluck="category",
    )
    if not tender_cats:
        return []

    matching_bidders = frappe.get_all(
        "Bidder Category",
        filters={"parenttype": "Bidder Profile", "category": ["in", tender_cats]},
        pluck="parent",
    )
    if not matching_bidders:
        return []

    eligible_bidders = frappe.get_all(
        "Bidder Profile",
        filters={
            "name": ["in", list(set(matching_bidders))],
            "status": "Verified",
            "notify_new_tenders": 1,
        },
        pluck="name",
    )
    if not eligible_bidders:
        return []

    return list(
        set(
            frappe.get_all(
                "Bidder User",
                filters={"parenttype": "Bidder Profile", "parent": ["in", eligible_bidders]},
                pluck="user",
            )
        )
    )


def get_tender_participant_emails(tender_name):
    """Return emails of bidders who have submitted bids or accepted invitations on a tender."""
    bidders = set(
        frappe.get_all(
            "Bid",
            filters={"tender": tender_name, "status": ["!=", "Withdrawn"]},
            pluck="bidder",
        )
    )
    invited = frappe.get_all(
        "Tender Invitee",
        filters={"parenttype": "Tender", "parent": tender_name, "response": ["in", ["Pending", "Accepted"]]},
        pluck="bidder",
    )
    bidders.update(invited)
    if not bidders:
        return []

    return list(
        set(
            frappe.get_all(
                "Bidder User",
                filters={"parenttype": "Bidder Profile", "parent": ["in", list(bidders)]},
                pluck="user",
            )
        )
    )
