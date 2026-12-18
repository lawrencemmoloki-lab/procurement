import frappe
from frappe.model.document import Document
from frappe.utils import flt, getdate, now_datetime

from bw_procurement.utils import get_bidder_for_user


def is_financial_seal_open(tender_name, bid_owner=None, user=None):
    user = user or frappe.session.user
    if user == "Administrator":
        return True
    if bid_owner and bid_owner == user:
        return True
    sub_method = frappe.db.get_value("Tender", tender_name, "submission_method") or "Single envelope"
    if sub_method == "Dual envelope":
        return bool(frappe.db.exists("Bid Opening", {"tender": tender_name, "stage": "Financial", "docstatus": 1}))
    return bool(frappe.db.exists("Bid Opening", {"tender": tender_name, "docstatus": 1}))


class Bid(Document):
    def onload(self):
        if not is_financial_seal_open(self.tender, self.owner):
            for field in ("bid_amount", "financial_amount", "bwp_amount", "financial_score", "total_score"):
                if self.meta.has_field(field):
                    self.set(field, None)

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
        for collection in ("documents", "technical_documents"):
            for doc_row in self.get(collection, []):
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
        sub_method = tender.get("submission_method") or "Single envelope"

        # Synchronize financial_amount <-> bid_amount and compute converted BWP amount
        if sub_method == "Dual envelope":
            if flt(self.get("financial_amount")) > 0 and not flt(self.get("bid_amount")):
                self.bid_amount = self.financial_amount
            elif flt(self.get("bid_amount")) > 0 and not flt(self.get("financial_amount")):
                self.financial_amount = self.bid_amount
            if flt(self.get("financial_amount")) <= 0 and not self.get("withdrawal_bid"):
                frappe.throw("Financial envelope amount is required for Dual envelope tenders (Reg 49).")
        else:
            if flt(self.get("bid_amount")) > 0 and not flt(self.get("financial_amount")):
                self.financial_amount = self.bid_amount

        rate = flt(self.get("fx_rate")) or 1.0
        self.fx_rate = rate

        self.bwp_amount = round(flt(self.bid_amount) * rate, 2)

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

        if tender.get("bid_validity_days") and (self.validity_days or 0) < tender.bid_validity_days:
            frappe.throw(f"Bid validity must be at least {tender.bid_validity_days} days.")

        # 4. Bidder verification & ownership
        if bidder.status != "Verified":
            frappe.throw("Your Bidder Profile must be Verified before bidding.")
        profile_users = [row.user for row in bidder.get("users", [])]
        if frappe.session.user != "Administrator" and frappe.session.user not in profile_users:
            frappe.throw("You are not authorized to bid for this profile.")

        # 5. PPRA Registration check via Organization Policy
        policy_name = frappe.db.get_value("Procurement Policy", {"organization": tender.organization}, "name")
        if policy_name and frappe.db.get_value("Procurement Policy", policy_name, "registration_required"):
            reg_no = getattr(bidder, "ppra_registration_number", None) or getattr(bidder, "ppra_registartion_number", None)
            if (
                not reg_no
                or not bidder.ppra_expiry_date
                or getdate(bidder.ppra_expiry_date) <= getdate()
            ):
                frappe.throw("Valid, unexpired PPRA registration is required for this organization.")

        # 6. Category overlap check
        tender_cats = {row.category for row in tender.get("categories", [])}
        bidder_cats = {row.category for row in bidder.get("categories", [])}
        if tender_cats and not tender_cats.intersection(bidder_cats):
            frappe.throw("Your Bidder Profile is not registered for any category required by this tender.")

        # 7. Duplicate active bid check
        duplicate = frappe.db.exists("Bid", {
            "tender": self.tender,
            "bidder": self.bidder,
            "status": ["!=", "Withdrawn"],
            "name": ["!=", self.name],
        })
        if duplicate:
            frappe.throw("You already have an active bid on this tender. Withdraw it before submitting another.")

    def after_insert(self):
        self._sync_vault_file_links()

    def on_update(self):
        self._sync_vault_file_links()

    def _sync_vault_file_links(self):
        for collection in ("documents", "technical_documents"):
            for doc_row in self.get(collection, []):
                if getattr(doc_row, "vault_document", None) and doc_row.file:
                    file_name = frappe.db.get_value("File", {"file_url": doc_row.file}, "name")
                    if file_name:
                        frappe.db.set_value("File", file_name, {
                            "attached_to_doctype": "Bid",
                            "attached_to_name": self.name,
                            "is_private": 1,
                        })
