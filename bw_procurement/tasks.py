import frappe
from frappe.utils import now_datetime

def close_expired_tenders():
    expired = frappe.get_all(
        "Tender",
        filters={"status": "Published", "closing_datetime": ["<", now_datetime()]},
        pluck="name"
    )
    for name in expired:
        frappe.db.set_value("Tender", name, "status", "Closed")
