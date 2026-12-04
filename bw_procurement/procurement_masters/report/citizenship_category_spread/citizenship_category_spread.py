# citizenship_category_spread.py
import frappe

def execute(filters=None):
    columns = [
        {"label": "Citizenship Category", "fieldname": "category", "fieldtype": "Data", "width": 200},
        {"label": "Verified Bidders", "fieldname": "bidder_count", "fieldtype": "Int", "width": 150},
        {"label": "Bids Submitted", "fieldname": "bids_count", "fieldtype": "Int", "width": 150},
        {"label": "Awards Won", "fieldname": "awards_count", "fieldtype": "Int", "width": 140},
        {"label": "Total Awarded Value", "fieldname": "awarded_value", "fieldtype": "Currency", "width": 180},
    ]

    profiles = frappe.get_all("Bidder Profile", fields=["name", "citizenship_category"])
    summary = {}
    for p in profiles:
        cat = p.citizenship_category or "Unspecified"
        summary.setdefault(cat, {"category": cat, "bidder_count": 0, "bids_count": 0, "awards_count": 0, "awarded_value": 0.0})
        summary[cat]["bidder_count"] += 1

    # Aggregate bids & submitted awards scoped by allowed Tenders
    allowed_tenders = frappe.get_list("Tender", pluck="name")
    if allowed_tenders:
        bids = frappe.get_all("Bid", filters={"tender": ["in", allowed_tenders]}, fields=["name", "bidder", "bid_amount"])
        for b in bids:
            cat = frappe.db.get_value("Bidder Profile", b.bidder, "citizenship_category") or "Unspecified"
            summary.setdefault(cat, {"category": cat, "bidder_count": 0, "bids_count": 0, "awards_count": 0, "awarded_value": 0.0})
            summary[cat]["bids_count"] += 1
            if frappe.db.exists("Award Decision", {"recommended_bid": b.name, "docstatus": 1}):
                summary[cat]["awards_count"] += 1
                summary[cat]["awarded_value"] += b.bid_amount or 0

    return columns, list(summary.values())
