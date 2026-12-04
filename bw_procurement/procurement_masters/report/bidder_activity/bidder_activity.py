# bidder_activity.py
import frappe

def execute(filters=None):
    columns = [
        {"label": "Bidder", "fieldname": "bidder", "fieldtype": "Link", "options": "Bidder Profile", "width": 200},
        {"label": "PPRA Number", "fieldname": "ppra_no", "fieldtype": "Data", "width": 150},
        {"label": "Status", "fieldname": "status", "fieldtype": "Data", "width": 120},
        {"label": "Bids Submitted", "fieldname": "bids_submitted", "fieldtype": "Int", "width": 140},
        {"label": "Awards Won", "fieldname": "awards_won", "fieldtype": "Int", "width": 130},
        {"label": "Win Rate %", "fieldname": "win_rate", "fieldtype": "Percent", "width": 120},
    ]

    allowed_tenders = frappe.get_list("Tender", pluck="name")
    bidders = frappe.get_all("Bidder Profile", fields=["name", "company_name", "ppra_registration_number", "status"])
    data = []
    for bp in bidders:
        bids = frappe.get_all("Bid", filters={"bidder": bp.name, "tender": ["in", allowed_tenders]}, pluck="name") if allowed_tenders else []
        wins = frappe.db.count("Award Decision", {"recommended_bid": ["in", bids], "docstatus": 1}) if bids else 0
        win_rate = (wins / len(bids) * 100) if bids else 0
        data.append({
            "bidder": bp.name,
            "ppra_no": bp.ppra_registration_number,
            "status": bp.status,
            "bids_submitted": len(bids),
            "awards_won": wins,
            "win_rate": round(win_rate, 1),
        })
    return columns, data
