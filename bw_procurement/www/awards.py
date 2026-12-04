import frappe

def get_context(context):
    awards = frappe.get_all(
        "Award Decision",
        filters={"docstatus": 1, "decision": "Award"},
        fields=["name", "tender", "bid", "amount", "published_on"],
        order_by="published_on desc"
    )
    context.awards = []
    for aw in awards:
        tender = frappe.db.get_value(
            "Tender", aw.tender, ["title", "organization", "status", "is_sensitive"], as_dict=True
        )
        if not tender or tender.status == "Cancelled" or tender.is_sensitive:
            continue
        bidder_id = frappe.db.get_value("Bid", aw.bid, "bidder")
        bidder_name = frappe.db.get_value("Bidder Profile", bidder_id, "company_name")

        # Reg 50(7), 125(b): Read-only public opening entries only after submitted Bid Opening
        opening_entries = []
        if frappe.db.exists("Bid Opening", {"tender": aw.tender, "docstatus": 1}):
            rows = frappe.get_all(
                "Bid Opening Entry",
                filters={"parent": aw.tender, "parenttype": "Bid Opening"},
                fields=["bidder", "amount"]
            )
            for r in rows:
                opening_entries.append({
                    "bidder_name": frappe.db.get_value("Bidder Profile", r.bidder, "company_name"),
                    "amount": r.amount
                })

        context.awards.append({
            "tender_name": aw.tender,
            "tender_title": tender.title,
            "organization": tender.organization,
            "awarded_bidder": bidder_name,
            "amount": aw.amount,
            "published_on": aw.published_on,
            "opening_entries": opening_entries
        })
