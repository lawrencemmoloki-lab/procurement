# Copyright (c) 2026, lawrence mmoloki and contributors
# For license information, please see license.txt

# import frappe
import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import get_datetime, now_datetime


class Tender(Document):
	def validate(self):
		self.validate_closing_date()
		self.validate_locked_fields()

	def validate_closing_date(self):
		if self.closing_datetime and get_datetime(self.closing_datetime) <= now_datetime():
			frappe.throw(_("Closing Date & Time must be in the future."))

	def validate_locked_fields(self):
		if self.is_new():
			return

		before = self.get_doc_before_save()
		if not before or before.status == "Draft":
			return

		locked_fields = ["closing_datetime", "description", "method", "visibility"]
		for field in locked_fields:
			if self.get(field) != before.get(field):
				frappe.throw(
					_("Cannot modify {0} after the tender has been published.").format(
						frappe.bold(self.meta.get_label(field))
					)
				)

		old_categories = [row.category for row in (before.get("categories") or [])]
		new_categories = [row.category for row in (self.get("categories") or [])]
		if old_categories != new_categories:
			frappe.throw(_("Cannot modify Categories after the tender has been published."))

	@frappe.whitelist()
	def publish(self):
		if self.status != "Draft":
			frappe.throw(_("Only Draft tenders can be published."))

		# 1. Organization must be Approved
		org_status = frappe.db.get_value("Organization", self.organization, "status")
		if org_status != "Approved":
			frappe.throw(_("Organization {0} must be Approved before publishing a tender.").format(self.organization))

		# 2. Procurement Policy must exist for the organization
		policy = frappe.db.get_value(
			"Procurement Policy",
			{"organization": self.organization},
			["name", "min_bidding_period_days"],
			as_dict=True,
		)
		if not policy:
			frappe.throw(_("No Procurement Policy found for Organization {0}.").format(self.organization))

		# 3. Closing time minus now >= min_bidding_period_days
		if not self.closing_datetime:
			frappe.throw(_("Closing Date & Time is required before publishing."))

		time_diff = get_datetime(self.closing_datetime) - now_datetime()
		min_days = policy.min_bidding_period_days or 0
		if time_diff.total_seconds() < (min_days * 86400):
			frappe.throw(
				_("Closing Date & Time must be at least {0} days from now per Procurement Policy.").format(min_days)
			)

		# 4. At least one category
		if not self.get("categories"):
			frappe.throw(_("Please add at least one Category before publishing."))

		# 5. Update status, timestamp, and save
		self.status = "Published"
		self.published_on = now_datetime()
		self.save()
