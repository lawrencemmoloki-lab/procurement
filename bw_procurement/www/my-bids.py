import frappe
from frappe.utils import getdate, today
from bw_procurement.utils import get_bidder_for_user

def get_context(context):
    if frappe.session.user == "Guest":
        frappe.throw("Please log in to view your bids.", frappe.PermissionError)

    bidder = get_bidder_for_user(frappe.session.user)
    context.bids = []
    if not bidder:
        return

    bids = frappe.get_all(
        "Bid",
        filters={"owner": frappe.session.user},
        fields=["name", "tender", "status", "submitted_on", "bid_amount", "currency"],
        order_by="creation desc"
    )

    current_date = getdate(today())
    for b in bids:
        tender_title = frappe.db.get_value("Tender", b.tender, "title")
        award = frappe.db.get_value(
            "Award Decision",
            {"tender": b.tender, "docstatus": 1},
            ["name", "cooling_off_end"],
            as_dict=True
        )
        in_cooling_off = bool(award and award.cooling_off_end and current_date <= getdate(award.cooling_off_end))
        context.bids.append({
            **b,
            "tender_title": tender_title,
            "cooling_off_end": award.cooling_off_end if award else None,
            "in_cooling_off": in_cooling_off
        })
