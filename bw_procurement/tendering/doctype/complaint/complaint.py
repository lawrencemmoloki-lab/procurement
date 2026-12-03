import frappe
from frappe.model.document import Document
from frappe.utils import now_datetime, getdate, today
from bw_procurement.utils import get_bidder_for_user

class Complaint(Document):
    def before_insert(self):
        bidder = get_bidder_for_user(frappe.session.user)
        if not bidder:
            frappe.throw("Only registered bidders can lodge a complaint.")
        self.complainant = bidder
        self.received_on = now_datetime()

    def validate(self):
        if not self.complainant:
            self.complainant = get_bidder_for_user(frappe.session.user)

        has_bid = frappe.db.exists("Bid", {
            "tender": self.tender,
            "bidder": self.complainant,
            "status": ["in", ["Submitted", "Opened", "Awarded", "Unsuccessful"]]
        })
        if not has_bid:
            frappe.throw("Only a bidder who participated in this tender can file a complaint.")

        if frappe.db.exists("Procurement Contract", {"tender": self.tender}):
            frappe.throw("Complaints cannot be lodged once a Contract exists for this tender (s.104(6)).")

        award = frappe.db.get_value(
            "Award Decision",
            {"tender": self.tender, "docstatus": 1},
            ["name", "cooling_off_end"],
            as_dict=True
        )
        if self.is_new():
            if not award or getdate(today()) > getdate(award.cooling_off_end):
                frappe.throw("Complaints must be lodged before the cooling-off period ends (s.106).")

        if not self.is_new() and self.has_value_changed("status"):
            if self.status in ("Dismissed", "Upheld", "Partly Upheld"):
                if "Accounting Officer" not in frappe.get_roles() and frappe.session.user != "Administrator":
                    frappe.throw("Only the Accounting Officer can record a complaint decision.")
                if not (self.decision or "").strip():
                    frappe.throw("Decision details are mandatory.")
                self.decided_on = today()

                if self.status == "Dismissed":
                    other_open = frappe.db.exists("Complaint", {
                        "tender": self.tender,
                        "status": ["in", ["Received", "Under Review"]],
                        "name": ["!=", self.name]
                    })
                    if not other_open:
                        frappe.db.set_value("Tender", self.tender, "status", "Awarded")

    def after_insert(self):
        frappe.db.set_value("Tender", self.tender, "status", "Under Complaint")
        tender_title = frappe.db.get_value("Tender", self.tender, "title")

        other_bidders = frappe.get_all(
            "Bid",
            filters={"tender": self.tender, "bidder": ["!=", self.complainant], "status": ["!=", "Withdrawn"]},
            pluck="bidder"
        )
        for bp in set(other_bidders):
            recipients = frappe.get_all(
                "Bidder User",
                filters={"parent": bp, "parenttype": "Bidder Profile"},
                pluck="user"
            )
            if not recipients:
                continue
            try:
                # Reg 171(2): Notice only — zero complaint grounds or complainant details
                frappe.sendmail(
                    recipients=recipients,
                    subject=f"Procurement Notice: {tender_title}",
                    message=f"Dear Bidder,<br><br>Please be advised that a complaint has been lodged regarding tender <b>{tender_title}</b>. Award proceedings are suspended pending review."
                )
            except frappe.OutgoingEmailError:
                frappe.log_error(f"Outgoing email not configured; skipped complaint notice for {bp}")
