import frappe
from frappe.utils import add_days, now_datetime, nowdate


def create_demo_data():
    frappe.set_user("Administrator")

    # 1. Ensure Category Code exists
    cat_code = frappe.db.get_value("Category Code", {}, "name")
    if not cat_code:
        cat_meta = frappe.get_meta("Category Code")
        cat_data = {"doctype": "Category Code"}
        for df in cat_meta.fields:
            if df.reqd and df.fieldtype in ("Data", "Small Text"):
                cat_data[df.fieldname] = "ICT-01"
        cat_code = frappe.get_doc(cat_data).insert(ignore_permissions=True).name

    # 2. Ensure Demo Users exist
    users = {
        "admin_pub": ("pub_admin@demo.bw", ["Organization Admin", "Procurement Officer"]),
        "officer_pub": ("pub_officer@demo.bw", ["Procurement Officer"]),
        "eval_pub": ("pub_eval@demo.bw", ["Evaluator"]),
        "ao_pub": ("pub_ao@demo.bw", ["Accounting Officer"]),
        "admin_priv": ("priv_admin@demo.bw", ["Organization Admin", "Procurement Officer"]),
        "bidder_1": ("kgalagadi@demo.bw", ["Bidder"]),
        "bidder_2": ("okavango@demo.bw", ["Bidder"]),
    }
    for email, roles in users.values():
        if not frappe.db.exists("User", email):
            frappe.get_doc({
                "doctype": "User",
                "email": email,
                "first_name": email.split("@")[0].replace("_", " ").title(),
                "enabled": 1,
                "roles": [{"role": r} for r in roles]
            }).insert(ignore_permissions=True)

    # 3. Create Two Organizations (1 Public, 1 Private) and Approve both
    orgs = {}
    for key, org_name, preset, admin_email in [
        ("public", "Ministry of Digital Transformation", "Public", "pub_admin@demo.bw"),
        ("private", "Botswana Mining Holdings (Pty) Ltd", "Private", "priv_admin@demo.bw"),
    ]:
        if not frappe.db.exists("Organization", {"organization_name": org_name}):
            org = frappe.get_doc({
                "doctype": "Organization",
                "organization_name": org_name,
                "policy_preset": preset,
                "members": [{"user": admin_email, "role": "Organization Admin", "active": 1}]
            }).insert(ignore_permissions=True)
            org.approve()
            # Ensure Public preset does not block demo tender without requisition
            pol = frappe.db.get_value("Procurement Policy", {"organization": org.name}, "name")
            if pol:
                frappe.db.set_value("Procurement Policy", pol, {
                    "require_requisition": 0,
                    "min_opening_witnesses": 1,
                    "min_evaluators": 1
                })
        else:
            org = frappe.get_doc("Organization", {"organization_name": org_name})
        orgs[key] = org

    # 4. Create Two Verified Bidders
    bidders = {}
    for key, comp, reg, ppra, user_email in [
        ("b1", "Kgalagadi Systems (Pty) Ltd", "BW000012345", "PPRA-2026-001", "kgalagadi@demo.bw"),
        ("b2", "Okavango Networks (Pty) Ltd", "BW000067890", "PPRA-2026-002", "okavango@demo.bw"),
    ]:
        if not frappe.db.exists("Bidder Profile", {"company_name": comp}):
            bp = frappe.get_doc({
                "doctype": "Bidder Profile",
                "company_name": comp,
                "registration_number": reg,
                "ppra_registration_number": ppra,
                "ppra_expiry_date": add_days(nowdate(), 240),
                "categories": [{"category": cat_code}],
                "users": [{"user": user_email}]
            }).insert(ignore_permissions=True)
            frappe.db.set_value("Bidder Profile", bp.name, "status", "Verified")
        else:
            bp = frappe.get_doc("Bidder Profile", {"company_name": comp})
        bidders[key] = bp

    # 5. Create Open Tender (Private Org) & Awarded Tender (Public Org)
    if not frappe.db.exists("Tender", {"title": "Supply of Enterprise Firewalls"}):
        frappe.get_doc({
            "doctype": "Tender",
            "title": "Supply of Enterprise Firewalls",
            "organization": orgs["private"].name,
            "status": "Published",
            "visibility": "Public",
            "description": "Supply, installation, and 3-year support for data center firewalls.",
            "categories": [{"category": cat_code}],
            "closing_datetime": add_days(now_datetime(), 14),
            "currency": "BWP"
        }).insert(ignore_permissions=True)

    if not frappe.db.exists("Tender", {"title": "National Cloud Hosting Infrastructure"}):
        t_awarded = frappe.get_doc({
            "doctype": "Tender",
            "title": "National Cloud Hosting Infrastructure",
            "organization": orgs["public"].name,
            "status": "Published",
            "visibility": "Public",
            "description": "Managed sovereign cloud infrastructure services.",
            "categories": [{"category": cat_code}],
            "closing_datetime": add_days(now_datetime(), 10),
            "reference_price": 500000,
            "currency": "BWP"
        }).insert(ignore_permissions=True)

        frappe.set_user("kgalagadi@demo.bw")
        bid1 = frappe.get_doc({"doctype": "Bid", "tender": t_awarded.name, "bid_amount": 480000, "integrity_declaration": 1}).insert()

        frappe.set_user("okavango@demo.bw")
        bid2 = frappe.get_doc({"doctype": "Bid", "tender": t_awarded.name, "bid_amount": 515000, "integrity_declaration": 1}).insert()

        frappe.set_user("Administrator")
        frappe.db.set_value("Tender", t_awarded.name, "closing_datetime", add_days(now_datetime(), -1))

        opening = frappe.get_doc({
            "doctype": "Bid Opening",
            "tender": t_awarded.name,
            "witness": [{"witness_name": "M. Kgosi (Oversight)", "designation": "Auditor", "confirmed": 1}]
        }).insert(ignore_permissions=True)
        opening.submit()

        ev = frappe.get_doc({
            "doctype": "Tender Evaluation",
            "tender": t_awarded.name,
            "members": [{"user": "pub_eval@demo.bw", "role": "Chair", "declaration_signed": 1}]
        }).insert(ignore_permissions=True)

        frappe.set_user("pub_eval@demo.bw")
        frappe.get_doc({"doctype": "Evaluation Sheet", "tender_evaluation": ev.name, "bid": bid1.name, "result": "Compliant"}).insert()
        frappe.get_doc({"doctype": "Evaluation Sheet", "tender_evaluation": ev.name, "bid": bid2.name, "result": "Compliant"}).insert()

        frappe.set_user("Administrator")
        rep = frappe.get_doc({"doctype": "Evaluation Report", "tender_evaluation": ev.name}).insert(ignore_permissions=True)
        rep.generate_results()
        rep.save()
        rep.submit()

        award = frappe.get_doc({
            "doctype": "Award Decision",
            "tender": t_awarded.name,
            "evaluation_report": rep.name,
            "decision": "Award",
            "bid": bid1.name
        }).insert(ignore_permissions=True)
        award.submit()

    frappe.db.commit()
    print("Demo dataset created successfully.")
