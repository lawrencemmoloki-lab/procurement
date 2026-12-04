import frappe


def get_context(context):
    context.no_cache = 1
    tender_name = frappe.form_dict.get("name")
    if not tender_name or not frappe.db.exists("Tender", tender_name):
        raise frappe.DoesNotExistError

    tender = frappe.get_doc("Tender", tender_name)

    # Block suspended organizations or unpublished tenders
    if tender.status not in ("Published", "Closed", "Awarded"):
        raise frappe.DoesNotExistError

    if tender.organization:
        org_status = frappe.db.get_value("Organization", tender.organization, "status")
        if org_status == "Suspended":
            raise frappe.DoesNotExistError

    context.tender = tender
    context.organization_name = (
        frappe.db.get_value("Organization", tender.organization, "organization_name")
        or tender.organization
    )

    # Public clarifications (omit bidder identity)
    context.clarifications = frappe.get_all(
        "Tender Clarification",
        filters={
            "tender": tender.name,
            "share_with_all": 1,
            "status": "Answered",
        },
        fields=["name", "question", "answer", "answered_on"],
        order_by="answered_on asc",
        ignore_permissions=True,
    )

    # Submitted addenda
    context.addenda = frappe.get_all(
        "Tender Addendum",
        filters={
            "tender": tender.name,
            "docstatus": 1,
        },
        fields=["name", "changes", "new_closing_datetime", "modified"],
        order_by="creation asc",
        ignore_permissions=True,
    )

    # Pre-bid meeting details
    context.pre_bid_meeting_on = tender.get("pre_bid_meeting_on")
    context.pre_bid_minutes = tender.get("pre_bid_minutes")

    # Shortlist (company names only when publish_shortlist == 1)
    shortlist = []
    if tender.get("publish_shortlist"):
        for row in tender.get("invited_bidders", []):
            company = frappe.db.get_value("Bidder Profile", row.bidder, "company_name") or row.bidder
            shortlist.append(company)
    context.shortlist = shortlist
