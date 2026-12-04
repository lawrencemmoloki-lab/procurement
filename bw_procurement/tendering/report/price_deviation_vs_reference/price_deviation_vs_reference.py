# price_deviation_vs_reference.py
import frappe

def execute(filters=None):
    columns = [
        {"label": "Tender", "fieldname": "tender", "fieldtype": "Link", "options": "Tender", "width": 160},
        {"label": "Organization", "fieldname": "organization", "fieldtype": "Link", "options": "Organization", "width": 180},
        {"label": "Reference Price", "fieldname": "reference_price", "fieldtype": "Currency", "width": 150},
        {"label": "Awarded / Lowest Bid", "fieldname": "bid_amount", "fieldtype": "Currency", "width": 160},
        {"label": "Deviation %", "fieldname": "deviation_pct", "fieldtype": "Percent", "width": 120},
    ]

    tenders = frappe.get_list(
        "Tender",
        filters={"reference_price": [">", 0]},
        fields=["name", "organization", "reference_price"],
    )
    data = []
    for t in tenders:
        awarded_bid = frappe.db.get_value("Award Decision", {"tender": t.name, "docstatus": 1}, "recommended_bid")
        bid_amt = (
            frappe.db.get_value("Bid", awarded_bid, "bid_amount")
            if awarded_bid
            else frappe.db.get_value("Bid", {"tender": t.name}, "min(bid_amount)")
        )
        if bid_amt:
            dev = ((bid_amt - t.reference_price) / t.reference_price) * 100
            data.append({
                "tender": t.name,
                "organization": t.organization,
                "reference_price": t.reference_price,
                "bid_amount": bid_amt,
                "deviation_pct": round(dev, 2),
            })
    return columns, data
