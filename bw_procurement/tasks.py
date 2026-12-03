import frappe
from frappe.utils import now_datetime, getdate, today, add_days

def close_expired_tenders():
    expired = frappe.get_all(
        "Tender",
        filters={"status": "Published", "closing_datetime": ["<", now_datetime()]},
        pluck="name"
    )
    for name in expired:
        frappe.db.set_value("Tender", name, "status", "Closed")

def check_ready_for_contract():
    awards = frappe.get_all(
        "Award Decision",
        filters={"docstatus": 1, "decision": "Award", "cooling_off_end": ["<", today()]},
        fields=["name", "tender"]
    )
    officers = frappe.get_all("Has Role", filters={"role": "Procurement Officer", "parenttype": "User"}, pluck="parent")
    if not officers:
        return

    for aw in awards:
        if frappe.db.exists("Procurement Contract", {"tender": aw.tender}):
            continue
        if frappe.db.exists("Complaint", {"tender": aw.tender, "status": ["in", ["Received", "Under Review"]]}):
            continue
        try:
            frappe.sendmail(
                recipients=list(set(officers)),
                subject=f"Ready for Contract: {aw.tender}",
                message=f"Cooling-off period has ended for tender <b>{aw.tender}</b> with no open complaints. Please proceed with Contract creation."
            )
        except frappe.OutgoingEmailError:
            pass

def check_overdue_complaints():
    complaints = frappe.get_all(
        "Complaint",
        filters={"status": ["in", ["Received", "Under Review"]]},
        fields=["name", "tender", "received_on"]
    )
    aos = frappe.get_all("Has Role", filters={"role": "Accounting Officer", "parenttype": "User"}, pluck="parent")
    if not aos:
        return

    current_date = getdate(today())
    for cmp in complaints:
        org = frappe.db.get_value("Tender", cmp.tender, "organization")
        policy = frappe.db.get_value("Procurement Policy", {"organization": org}, "name")
        days = frappe.db.get_value("Procurement Policy", policy, "complaint_decision_days") if policy else 20
        deadline = add_days(getdate(cmp.received_on), days or 20)
        if current_date > deadline:
            try:
                frappe.sendmail(
                    recipients=list(set(aos)),
                    subject=f"Overdue Complaint Decision: {cmp.name}",
                    message=f"Complaint <b>{cmp.name}</b> on tender <b>{cmp.tender}</b> has exceeded the {days or 20}-day decision deadline."
                )
            except frappe.OutgoingEmailError:
                pass
