import frappe
from bw_procurement.utils import get_bidder_for_user

def get_context(context):
    tender_name = frappe.form_dict.get("name")
    if not tender_name or not frappe.db.exists("Tender", tender_name):
        raise frappe.DoesNotExistError

    tender = frappe.get_doc("Tender", tender_name)
    if tender.status != "Published":
        raise frappe.DoesNotExistError

    user = frappe.session.user
    bidder_name = get_bidder_for_user(user) if user != "Guest" else None

    if tender.visibility != "Public":
        invited = [row.bidder for row in tender.get("invited_bidders", [])]
        if bidder_name not in invited:
            raise frappe.DoesNotExistError

    context.tender = {
        "name": tender.name,
        "title": tender.title,
        "organization": tender.organization,
        "procurement_class": tender.get("procurement_class"),
        "method": tender.get("method"),
        "closing_datetime": tender.closing_datetime,
        "categories": tender.get("categories", []),
        "bid_validity_days": tender.get("bid_validity_days"),
        "description": tender.description,
    }

    context.is_guest = (user == "Guest")
    context.can_bid = False
    if bidder_name:
        status = frappe.db.get_value("Bidder Profile", bidder_name, "status")
        if status == "Verified" and frappe.utils.now_datetime() < tender.closing_datetime:
            context.can_bid = True
