import frappe
from frappe.utils import date_diff, flt, now_datetime, today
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
    context.ppra_days_remaining = date_diff(bidder.ppra_expiry_date, today()) if bidder.ppra_expiry_date else None

    invitee_rows = frappe.get_all(
        "Tender Invitee",
        filters={"parenttype": "Tender", "bidder": bidder_name, "response": ["in", ["Pending", "Accepted"]]},
        fields=["parent", "token", "response", "invited_on"],
        ignore_permissions=True,
    )
    open_invitations = []
    for row in invitee_rows:
        t_info = frappe.db.get_value("Tender", row.parent, ["name", "title", "organization", "status", "closing_datetime"], as_dict=True)
        if t_info and t_info.status == "Published" and t_info.closing_datetime and t_info.closing_datetime > now_datetime():
            open_invitations.append({
                "tender": t_info.name, "title": t_info.title, "organization": t_info.organization,
                "closing_datetime": t_info.closing_datetime, "response": row.response, "token": row.token,
            })
    context.open_invitations = open_invitations

    all_bids = frappe.get_all(
        "Bid",
        filters={"bidder": bidder_name, "status": ["not in", ["Withdrawn"]]},
        fields=["name", "tender", "organization", "bid_amount", "status", "submitted_on"],
        order_by="submitted_on desc",
        ignore_permissions=True,
    )

    total_submitted = len(all_bids)
    awarded_count = 0
    outcome_days = []
    enriched_bids = []

    for b in all_bids:
        t_meta = frappe.db.get_value("Tender", b.tender, ["title", "status", "closing_datetime", "reference_price"], as_dict=True) or frappe._dict()
        award_doc = frappe.db.get_value("Award Decision", {"tender": b.tender, "docstatus": 1}, ["bid", "creation"], as_dict=True)

        if b.status == "Awarded" or (award_doc and award_doc.bid == b.name):
            awarded_count += 1
        if award_doc and t_meta.closing_datetime:
            outcome_days.append(max(date_diff(award_doc.creation, t_meta.closing_datetime), 0))

        ref_deviation_pct = None
        if t_meta.status == "Awarded" and flt(t_meta.reference_price) > 0:
            ref_deviation_pct = round(((flt(b.bid_amount) - flt(t_meta.reference_price)) / flt(t_meta.reference_price)) * 100, 2)

        b["tender_title"] = t_meta.title or b.tender
        b["ref_deviation_pct"] = ref_deviation_pct
        enriched_bids.append(b)

    context.stats = {
        "submitted": total_submitted,
        "awarded": awarded_count,
        "win_rate": round((awarded_count / total_submitted) * 100, 1) if total_submitted else 0.0,
        "avg_days_to_outcome": round(sum(outcome_days) / len(outcome_days), 1) if outcome_days else None,
    }
    context.active_bids = enriched_bids

    contracts = frappe.get_all("Procurement Contract", filters={"bidder": bidder_name}, fields=["name", "tender"], ignore_permissions=True)
    contract_feedback = []
    for c in contracts:
        ear = frappe.db.get_value("End of Activity Report", {"contract": c.name, "docstatus": 1}, ["name"], as_dict=True)
        if ear:
            rows = frappe.get_all("Activity Performance Row", filters={"parent": ear.name, "parenttype": "End of Activity Report"}, fields=["*"], ignore_permissions=True)
            contract_feedback.append({"contract": c.name, "tender": c.tender, "rows": rows})
    context.contract_feedback = contract_feedback

    bidder_categories = [row.category for row in bidder.get("categories", []) if row.category]
    matching_awards = []
    if bidder_categories:
        matching_tenders = frappe.get_all("Tender Category", filters={"parenttype": "Tender", "category": ["in", bidder_categories]}, pluck="parent", ignore_permissions=True)
        if matching_tenders:
            award_filters = {"docstatus": 1, "tender": ["in", list(set(matching_tenders))]}
            if frappe.get_meta("Award Decision").has_field("is_sensitive"):
                award_filters["is_sensitive"] = 0
            matching_awards = frappe.get_all("Award Decision", filters=award_filters, fields=["name", "tender", "amount as bid_amount", "creation"], order_by="creation desc", limit=10, ignore_permissions=True)
            for aw in matching_awards:
                aw["organization"] = frappe.db.get_value("Tender", aw.tender, "organization")
    context.recent_awards = matching_awards
