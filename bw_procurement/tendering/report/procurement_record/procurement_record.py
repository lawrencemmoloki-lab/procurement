import frappe

def execute(filters=None):
    filters = filters or {}
    tender_name = filters.get("tender")
    columns = [
        {"label": "Stage", "fieldname": "stage", "fieldtype": "Data", "width": 180},
        {"label": "DocType", "fieldname": "dt", "fieldtype": "Data", "width": 180},
        {"label": "Document", "fieldname": "docname", "fieldtype": "Dynamic Link", "options": "dt", "width": 180},
        {"label": "Status / Outcome", "fieldname": "status", "fieldtype": "Data", "width": 160},
        {"label": "Timestamp", "fieldname": "ts", "fieldtype": "Datetime", "width": 180}
    ]
    if not tender_name:
        return columns, []

    data = []
    tender = frappe.get_doc("Tender", tender_name)
    if tender.get("requisition"):
        req = frappe.db.get_value("Procurement Requisition", tender.requisition, ["name", "workflow_state", "creation"], as_dict=True)
        if req:
            data.append({"stage": "1. Requisition", "dt": "Procurement Requisition", "docname": req.name, "status": req.workflow_state, "ts": req.creation})

    data.append({"stage": "2. Tender", "dt": "Tender", "docname": tender.name, "status": tender.status, "ts": tender.published_on or tender.creation})

    for b in frappe.get_all("Bid", filters={"tender": tender_name}, fields=["name", "status", "submitted_on"]):
        data.append({"stage": "3. Bid", "dt": "Bid", "docname": b.name, "status": b.status, "ts": b.submitted_on})

    for op in frappe.get_all("Bid Opening", filters={"tender": tender_name}, fields=["name", "docstatus", "opened_on"]):
        data.append({"stage": "4. Opening", "dt": "Bid Opening", "docname": op.name, "status": "Submitted" if op.docstatus == 1 else "Draft", "ts": op.opened_on})

    ev = frappe.db.get_value("Tender Evaluation", {"tender": tender_name}, "name")
    if ev:
        for s in frappe.get_all("Evaluation Sheet", filters={"tender_evaluation": ev}, fields=["name", "result", "creation"]):
            data.append({"stage": "5. Evaluation Sheet", "dt": "Evaluation Sheet", "docname": s.name, "status": s.result, "ts": s.creation})
        for rep in frappe.get_all("Evaluation Report", filters={"tender_evaluation": ev}, fields=["name", "docstatus", "creation"]):
            data.append({"stage": "6. Evaluation Report", "dt": "Evaluation Report", "docname": rep.name, "status": "Submitted" if rep.docstatus == 1 else "Draft", "ts": rep.creation})

    for aw in frappe.get_all("Award Decision", filters={"tender": tender_name}, fields=["name", "decision", "published_on"]):
        data.append({"stage": "7. Award Decision", "dt": "Award Decision", "docname": aw.name, "status": aw.decision, "ts": aw.published_on})

    for cmp in frappe.get_all("Complaint", filters={"tender": tender_name}, fields=["name", "status", "received_on"]):
        data.append({"stage": "8. Complaint", "dt": "Complaint", "docname": cmp.name, "status": cmp.status, "ts": cmp.received_on})

    for ctr in frappe.get_all("Procurement Contract", filters={"tender": tender_name}, fields=["name", "status", "creation"]):
        data.append({"stage": "9. Contract", "dt": "Procurement Contract", "docname": ctr.name, "status": ctr.status, "ts": ctr.creation})

    return columns, data
