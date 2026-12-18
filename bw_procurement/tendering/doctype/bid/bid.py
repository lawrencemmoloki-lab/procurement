import frappe
from frappe.model.document import Document
from frappe.utils import getdate, now_datetime

from bw_procurement.utils import get_bidder_for_user


class Bid(Document):
    def before_insert(self):
        if not (self.bidder and frappe.session.user == "Administrator"):
            bidder = get_bidder_for_user(frappe.session.user)
            if not bidder:
                frappe.throw("You must have a Bidder Profile to submit a bid.")
            self.bidder = bidder
        self.organization = frappe.db.get_value("Tender", self.tender, "organization")
        self.status = "Submitted"
        self.submitted_on = now_datetime()

    def validate(self):
        # Copy attached vault document file URL server-side and verify ownership
        for doc_row in self.get("documents", []):
            if getattr(doc_row, "vault_document", None):
                vault_row = frappe.db.get_value(
                    "Bidder Document",
                    doc_row.vault_document,
                    ["parent", "file", "document_type"],
                    as_dict=True,
                )
                if not vault_row or vault_row.parent != self.bidder:
                    frappe.throw("Invalid vault document selected.")
                doc_row.file = vault_row.file
        tender = frappe.get_doc("Tender", self.tender)
        bidder = frappe.get_doc("Bidder Profile", self.bidder)

        # 1. Block edits after closing
        if now_datetime() >= tender.closing_datetime:
            frappe.throw("This tender has closed. Bids can no longer be submitted or edited.")

        # 2. Handle withdrawal before closing (Reg 51)
        if self.get("withdrawal_bid"):
            self.status = "Withdrawn"
            return

        # 3. Integrity declaration & Tender status
        if not self.integrity_declaration:
            frappe.throw("You must accept the integrity declaration.")
        if tender.status != "Published":
            frappe.throw("Bids can only be submitted on Published tenders.")

        # 4. Bidder verification & ownership
        if bidder.status != "Verified":
            frappe.throw("Your Bidder Profile must be Verified before bidding.")
        profile_users = [row.user for row in bidder.get("users", [])]
        if frappe.session.user != "Administrator" and frappe.session.user not in profile_users:
            frappe.throw("You are not authorized to bid for this profile.")

        # 5. PPRA Registration check via Organization Policy
        policy_name = frappe.db.get_value("Procurement Policy", {"organization": tender.organization}, "name")
        if policy_name and frappe.db.get_value("Procurement Policy", policy_name, "registration_required"):
            if (
                not (getattr(bidder, "ppra_registration_number", None) or getattr(bidder, "ppra_registartion_number", None))
                or not bidder.ppra_expiry_date
                or getdate(bidder.ppra_expiry_date) <= getdate()
            ):
                frappe.throw("Valid, unexpired PPRA registration is required for this organization.")

        # 6. Category overlap check
        tender_cats = {row.category for row in tender.get("categories", [])}
        bidder_cats = {row.category for row in bidder.get("categories", [])}
        if tender_cats and not tender_cats.intersection(bidder_cats):
            frappe.throw("Your registered categories do not match this tender.")

        # 7. Invite-only & acceptance check
        if tender.visibility == "Invite only":
            invited = {row.bidder for row in tender.get("invited_bidders", [])}
            if self.bidder not in invited:
                frappe.throw("This tender is invite-only.")

            accepted = frappe.db.exists(
                "Tender Invitee",
                {
                    "parent": self.tender,
                    "bidder": self.bidder,
                    "response": "Accepted",
                },
            )
            if not accepted:
                frappe.throw("You must accept the tender invitation before submitting a bid on an invite-only tender.")

        # 8. Validity days check (Reg 46)
        if tender.get("bid_validity_days") and (self.validity_days or 0) < tender.bid_validity_days:
            frappe.throw(f"Bid validity must be at least {tender.bid_validity_days} days.")

        # 9. Duplicate active bid check
        duplicate = frappe.db.exists(
            "Bid",
            {
                "tender": self.tender,
                "bidder": self.bidder,
                "status": ["in", ["Submitted", "Opened"]],
                "name": ["!=", self.name],
            },
        )
        if duplicate:
            frappe.throw("You already have an active bid on this tender.")

    def after_insert(self):
        self._sync_vault_file_links()

    def on_update(self):
        self._sync_vault_file_links()

    def _sync_vault_file_links(self):
        for doc_row in self.get("documents", []):
            if getattr(doc_row, "vault_document", None) and doc_row.file:
                file_name = frappe.db.get_value("File", {"file_url": doc_row.file}, "name")
                if file_name:
                    frappe.db.set_value("File", file_name, {
                        "attached_to_doctype": "Bid",
                        "attached_to_name": self.name,
                        "is_private": 1,
                    })
