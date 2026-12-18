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


def check_vault_document_expiry():
    current = getdate(today())
    docs = frappe.get_all(
        "Bidder Document",
        filters={"parenttype": "Bidder Profile", "expiry_date": ["is", "set"]},
        fields=["name", "parent", "document_type", "expiry_date", "status", "last_alerted_at"],
        ignore_permissions=True,
    )
    for d in docs:
        days_left = date_diff(getdate(d.expiry_date), current)
        if days_left < 0:
            if d.status != "Expired":
                frappe.db.set_value("Bidder Document", d.name, "status", "Expired")
            continue

        matched_threshold = None
        for threshold in (90, 30, 7):
            if days_left <= threshold:
                matched_threshold = threshold

        if matched_threshold is None:
            if d.status != "Valid":
                frappe.db.set_value("Bidder Document", d.name, "status", "Valid")
            continue

        new_status = "Expiring"
        if d.status != new_status:
            frappe.db.set_value("Bidder Document", d.name, "status", new_status)

        # Idempotency: skip if already alerted within the current threshold window
        if d.last_alerted_at:
            days_since_alert = date_diff(current, getdate(d.last_alerted_at))
            if days_since_alert < matched_threshold:
                continue

        recipients = frappe.get_all(
            "Bidder User",
            filters={"parent": d.parent, "parenttype": "Bidder Profile"},
            pluck="user",
            ignore_permissions=True,
        )
        company = frappe.db.get_value("Bidder Profile", d.parent, "company_name") or d.parent
        if recipients:
            try:
                frappe.sendmail(
                    recipients=list(set(recipients)),
                    subject=f"Vault Document Expiring in {days_left} Days: {d.document_type}",
                    message=(
                        f"Dear {company}, your vault document '{d.document_type}' "
                        f"expires on {d.expiry_date} ({days_left} day(s) remaining)."
                    ),
                )
            except frappe.OutgoingEmailError:
                pass
        frappe.db.set_value("Bidder Document", d.name, "last_alerted_at", now_datetime())


def send_tender_subscription_alerts():
    now = now_datetime()
    subs = frappe.get_all(
        "Bidder Alert Subscription",
        filters={"parenttype": "Bidder Profile", "active": 1},
        fields=[
            "name", "parent", "procurement_class", "category",
            "organization", "frequency", "last_sent", "unsubscribe_token",
        ],
        ignore_permissions=True,
    )
    if not subs:
        return

    suspended_orgs = set(
        frappe.get_all("Organization", filters={"status": "Suspended"}, pluck="name", ignore_permissions=True)
    )
    approved_orgs = set(
        frappe.get_all("Organization", filters={"status": "Approved"}, pluck="name", ignore_permissions=True)
    )

    for sub in subs:
        if sub.last_sent:
            elapsed_days = date_diff(getdate(now), getdate(sub.last_sent))
            min_gap = 7 if sub.frequency == "Weekly" else 1
            if elapsed_days < min_gap:
                continue

        if not sub.unsubscribe_token:
            token = frappe.generate_hash(length=32)
            frappe.db.set_value("Bidder Alert Subscription", sub.name, "unsubscribe_token", token)
            sub.unsubscribe_token = token

        if frappe.db.get_value("Bidder Profile", sub.parent, "status") != "Verified":
            continue

        filters = [
            ["Tender", "status", "=", "Published"],
            ["Tender", "visibility", "=", "Public"],
            ["Tender", "closing_datetime", ">", now],
        ]
        if sub.last_sent:
            filters.append(["Tender", "creation", ">=", sub.last_sent])
        if sub.procurement_class:
            filters.append(["Tender", "procurement_class", "=", sub.procurement_class])
        if sub.organization:
            filters.append(["Tender", "organization", "=", sub.organization])
        if sub.category:
            cat_tenders = frappe.get_all(
                "Tender Category",
                filters={"parenttype": "Tender", "category": sub.category},
                pluck="parent",
                ignore_permissions=True,
            )
            if not cat_tenders:
                frappe.db.set_value("Bidder Alert Subscription", sub.name, "last_sent", now)
                continue
            filters.append(["Tender", "name", "in", list(set(cat_tenders))])

        tenders = frappe.get_all(
            "Tender",
            filters=filters,
            fields=["name", "title", "organization", "closing_datetime"],
            ignore_permissions=True,
        )
        tenders = [
            t for t in tenders
            if t.organization in approved_orgs and t.organization not in suspended_orgs
        ]

        if tenders:
            recipients = frappe.get_all(
                "Bidder User",
                filters={"parent": sub.parent, "parenttype": "Bidder Profile"},
                pluck="user",
                ignore_permissions=True,
            )
            if recipients:
                lines = []
                for t in tenders:
                    org_label = frappe.db.get_value("Organization", t.organization, "organization_name") or t.organization
                    link = frappe.utils.get_url(f"/tender?name={t.name}")
                    lines.append(f"- {t.title} | {org_label} | Closes: {t.closing_datetime} | {link}")
                unsub_url = frappe.utils.get_url(f"/unsubscribe?token={sub.unsubscribe_token}")
                body = (
                    "New published tenders matching your subscription:\n\n"
                    + "\n".join(lines)
                    + f"\n\nUnsubscribe: {unsub_url}"
                )
                try:
                    frappe.sendmail(
                        recipients=list(set(recipients)),
                        subject=f"New Tender Alerts ({len(tenders)} matching)",
                        message=body,
                    )
                except frappe.OutgoingEmailError:
                    pass


        frappe.db.set_value("Bidder Alert Subscription", sub.name, "last_sent", now)


def invalidate_tenders_cache(doc, method=None):
    from bw_procurement.www.tenders.index import clear_tenders_cache
    clear_tenders_cache()

def check_overdue_payment_certificates():
    soon = add_days(today(), 5)
    certs = frappe.get_all(
        "Payment Certificate",
        filters={"docstatus": 1, "due_date": ["<=", soon]},
        fields=["name", "contract", "due_date", "amount"],
    )
    officers = frappe.get_all("Has Role", filters={"role": ["in", ["Finance Officer", "Accounting Officer"]], "parenttype": "User"}, pluck="parent")
    if not officers:
        return
    for c in certs:
        subj = f"Payment Certificate Due Soon/Overdue (Reg 115): {c.name}"
        if frappe.db.exists("Notification Log", {"subject": subj}):
            continue
        for u in set(officers):
            frappe.get_doc({
                "doctype": "Notification Log", "for_user": u, "subject": subj,
                "type": "Alert", "document_type": "Payment Certificate", "document_name": c.name,
            }).insert(ignore_permissions=True)

def check_technical_publish_due():
    reports = frappe.get_all(
        "Evaluation Report",
        filters={"docstatus": 1, "approved_by_ao": 1, "tech_publish_due": ["<=", add_days(today(), 1)]},
        fields=["name", "tender_evaluation", "tech_publish_due"],
    )
    officers = frappe.get_all("Has Role", filters={"role": "Procurement Officer", "parenttype": "User"}, pluck="parent")
    if not officers:
        return
    for r in reports:
        subj = f"Technical Outcome Publication Due (Reg 55(6)): {r.name}"
        if frappe.db.exists("Notification Log", {"subject": subj}):
            continue
        for u in set(officers):
            frappe.get_doc({
                "doctype": "Notification Log", "for_user": u, "subject": subj,
                "type": "Alert", "document_type": "Evaluation Report", "document_name": r.name,
            }).insert(ignore_permissions=True)
