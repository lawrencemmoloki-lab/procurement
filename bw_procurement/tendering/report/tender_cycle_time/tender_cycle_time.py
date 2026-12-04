# tender_cycle_time.py
import frappe
from frappe.utils import date_diff

def execute(filters=None):
    columns = [
        {"label": "Tender", "fieldname": "tender", "fieldtype": "Link", "options": "Tender", "width": 160},
        {"label": "Organization", "fieldname": "organization", "fieldtype": "Link", "options": "Organization", "width": 180},
        {"label": "Method", "fieldname": "method", "fieldtype": "Data", "width": 160},
        {"label": "Publish to Opening (Days)", "fieldname": "days_to_open", "fieldtype": "Int", "width": 180},
        {"label": "Publish to Award (Days)", "fieldname": "days_to_award", "fieldtype": "Int", "width": 180},
    ]

    allowed_tenders = frappe.get_list("Tender", fields=["name", "organization", "method", "creation"])
    data = []
    for t in allowed_tenders:
        opening_date = frappe.db.get_value("Bid Opening", {"tender": t.name, "docstatus": 1}, "creation")
        award_date = frappe.db.get_value("Award Decision", {"tender": t.name, "docstatus": 1}, "creation")
        data.append({
            "tender": t.name,
            "organization": t.organization,
            "method": t.method,
            "days_to_open": date_diff(opening_date, t.creation) if opening_date else None,
            "days_to_award": date_diff(award_date, t.creation) if award_date else None,
        })
    return columns, data
