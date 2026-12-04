import frappe
from frappe.utils import date_diff, now_datetime, today

from bw_procurement.utils import get_bidder_for_user


def get_context(context):
    context.no_cache = 1
    if frappe.session.user == "Guest":
        frappe.throw("Please log in to view your bidder dashboard.", frappe.PermissionError)

    bidder_name = get_bidder_for_user(frappe.session.user)
    if not bidder_name:
        context.bidder = None
        return

    bidder = frappe.get_doc("Bidder Profile", bidder_name)
    context.bidder = bidder

    # 1. PPRA expiry countdown
    if bidder.ppra_expiry_date:
        context.ppra_days_remaining = date_diff(bidder.ppra_expiry_date, today())
    else:
        context.ppra_days_remaining = None

    # 2. Open invitations (/invitation?token=...)
    invitee_rows = frappe.get_all(
        "Tender Invitee",
        filters={
            "parenttype": "Tender",
            "bidder": bidder_name,
            "response": ["in", ["Pending", "Accepted"]],
        },
        fields=["parent", "token", "response", "invited_on"],
        ignore_permissions=True,
    )

    open_invitations = []
    for row in invitee_rows:
        tender_info = frappe.db.get_value(
            "Tender",
            row.parent,
            ["name", "title", "organization", "status", "closing_datetime"],
            as_dict=True,
        )
        if (
            tender_info
            and tender_info.status == "Published"
            and tender_info.closing_datetime
            and tender_info.closing_datetime > now_datetime()
        ):
            open_invitations.append({
                "tender": tender_info.name,
                "title": tender_info.title,
                "organization": tender_info.organization,
                "closing_datetime": tender_info.closing_datetime,
                "response": row.response,
                "token": row.token,
            })
    context.open_invitations = open_invitations

    # 3. Active bids
    context.active_bids = frappe.get_all(
        "Bid",
        filters={
            "bidder": bidder_name,
            "status": ["not in", ["Withdrawn"]],
        },
        fields=["name", "tender", "organization", "bid_amount", "status", "submitted_on"],
        order_by="submitted_on desc",
        ignore_permissions=True,
    )

    # 4. Recent public awards matching bidder's registered categories
    bidder_categories = [row.category for row in bidder.get("categories", []) if row.category]
    matching_awards = []

    if bidder_categories:
        matching_tenders = frappe.get_all(
            "Tender Category",
            filters={
                "parenttype": "Tender",
                "category": ["in", bidder_categories],
            },
            pluck="parent",
            ignore_permissions=True,
        )

        if matching_tenders:
            award_filters = {
                "docstatus": 1,
                "tender": ["in", list(set(matching_tenders))],
            }
            if frappe.get_meta("Award Decision").has_field("is_sensitive"):
                award_filters["is_sensitive"] = 0

            matching_awards = frappe.get_all(
                "Award Decision",
                filters=award_filters,
                fields=["name", "tender", "organization", "bidder", "bid_amount", "creation"],
                order_by="creation desc",
                limit_page_length=10,
                ignore_permissions=True,
            )

    context.recent_awards = matching_awards
