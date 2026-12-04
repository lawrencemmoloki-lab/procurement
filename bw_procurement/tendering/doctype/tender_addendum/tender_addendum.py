import frappe
from frappe.model.document import Document
from frappe.utils import now_datetime, get_datetime

class TenderAddendum(Document):
    def validate(self):
        tender = frappe.get_doc("Tender", self.tender)
        if tender.status != "Published" or now_datetime() >= tender.closing_datetime:
            frappe.throw("Addenda cannot be issued after the tender has closed.")

    def on_submit(self):
        tender = frappe.get_doc("Tender", self.tender)
        if self.new_closing_datetime and get_datetime(self.new_closing_datetime) > get_datetime(tender.closing_datetime):
            frappe.db.set_value("Tender", self.tender, "closing_datetime", self.new_closing_datetime)

        bidders = frappe.get_all("Bid", filters={"tender": self.tender}, pluck="bidder")
        for bp in set(bidders):
            users = frappe.get_all("Bidder User", filters={"parent": bp, "parenttype": "Bidder Profile"}, pluck="user")
            if users:
                try:
                    frappe.sendmail(
                        recipients=users,
                        subject=f"Tender Addendum Issued: {tender.title}",
                        message=f"An addendum ({self.name}) has been issued for tender <b>{tender.title}</b>. Please review the updated tender notice."
                    )
                except frappe.OutgoingEmailError:
                    pass
