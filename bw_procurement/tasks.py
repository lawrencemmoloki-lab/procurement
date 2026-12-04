import frappe
from frappe.utils import now_datetime, getdate, today, add_days, date_diff

def close_expired_tenders():
    for name in frappe.get_all("Tender", filters={"status": "Published", "closing_datetime": ["<", now_datetime()]}, pluck="name"):
        frappe.db.set_value("Tender", name, "status", "Closed")

def check_ppra_expiry():
    current = getdate(today())
    bidders = frappe.get_all(
        "Bidder Profile",
        filters={"ppra_expiry_date": ["is", "set"]},
        fields=["name", "company_name", "ppra_expiry_date", "ppra_status", "last_ppra_notice_days"]
    )
    for bp in bidders:
        days_left = date_diff(getdate(bp.ppra_expiry_date), current)
        if days_left < 0 and bp.ppra_status != "Expired":
            frappe.db.set_value("Bidder Profile", bp.name, "ppra_status", "Expired")

        for threshold in (90, 30, 7):
            if 0 <= days_left <= threshold and bp.last_ppra_notice_days != threshold:
                recipients = frappe.get_all("Bidder User", filters={"parent": bp.name, "parenttype": "Bidder Profile"}, pluck="user")
                if recipients:
                    try:
                        frappe.sendmail(
                            recipients=recipients,
                            subject=f"PPRA Registration Expiring in {days_left} Days",
                            message=f"Dear {bp.company_name}, your PPRA registration expires on {bp.ppra_expiry_date}. Please renew within 3 months of lapse (s.97)."
                        )
                    except frappe.OutgoingEmailError:
                        pass
                frappe.db.set_value("Bidder Profile", bp.name, {
                    "ppra_status": "Expiring Soon",
                    "last_ppra_notice_days": threshold
                })
                break

def check_ready_for_contract():
    awards = frappe.get_all("Award Decision", filters={"docstatus": 1, "decision": "Award", "cooling_off_end": ["<", today()]}, fields=["name", "tender"])
    officers = frappe.get_all("Has Role", filters={"role": "Procurement Officer", "parenttype": "User"}, pluck="parent")
    if not officers:
        return
    for aw in awards:
        if frappe.db.exists("Procurement Contract", {"tender": aw.tender}) or frappe.db.exists("Complaint", {"tender": aw.tender, "status": ["in", ["Received", "Under Review"]]}):
            continue
        subj = f"Ready for Contract: {aw.tender}"
        if frappe.db.exists("Notification Log", {"subject": subj}):
            continue
        for u in set(officers):
            frappe.get_doc({"doctype": "Notification Log", "for_user": u, "subject": subj, "type": "Alert", "document_type": "Tender", "document_name": aw.tender}).insert(ignore_permissions=True)

def check_overdue_complaints():
    complaints = frappe.get_all("Complaint", filters={"status": ["in", ["Received", "Under Review"]]}, fields=["name", "tender", "received_on"])
    aos = frappe.get_all("Has Role", filters={"role": "Accounting Officer", "parenttype": "User"}, pluck="parent")
    if not aos:
        return
    current = getdate(today())
    for cmp in complaints:
        org = frappe.db.get_value("Tender", cmp.tender, "organization")
        policy = frappe.db.get_value("Procurement Policy", {"organization": org}, "name")
        days = frappe.db.get_value("Procurement Policy", policy, "complaint_decision_days") if policy else 20
        if current > add_days(getdate(cmp.received_on), days or 20):
            subj = f"Overdue Complaint Decision: {cmp.name}"
            if frappe.db.exists("Notification Log", {"subject": subj}):
                continue
            for u in set(aos):
                frappe.get_doc({"doctype": "Notification Log", "for_user": u, "subject": subj, "type": "Alert", "document_type": "Complaint", "document_name": cmp.name}).insert(ignore_permissions=True)

def check_ending_contracts():
    soon = add_days(today(), 14)
    contracts = frappe.get_all("Procurement Contract", filters={"end_date": ["<=", soon], "status": ["in", ["Signed", "Active"]]}, fields=["name", "tender", "end_date"])
    officers = frappe.get_all("Has Role", filters={"role": "Procurement Officer", "parenttype": "User"}, pluck="parent")
    if not officers:
        return
    for c in contracts:
        if frappe.db.exists("End of Activity Report", {"contract": c.name}):
            continue
        subj = f"End of Activity Report Due: {c.name}"
        if frappe.db.exists("Notification Log", {"subject": subj}):
            continue
        for u in set(officers):
            frappe.get_doc({"doctype": "Notification Log", "for_user": u, "subject": subj, "type": "Alert", "document_type": "Procurement Contract", "document_name": c.name}).insert(ignore_permissions=True)
