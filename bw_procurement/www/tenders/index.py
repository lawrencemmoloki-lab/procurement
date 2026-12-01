import frappe
from frappe.utils import get_datetime, now_datetime

no_cache = 1


def get_context(context):
	now = now_datetime()

	tenders = frappe.get_all(
		"Tender",
		filters={
			"status": "Published",
			"visibility": "Public",
			"closing_datetime": [">", now],
		},
		fields=[
			"name",
			"title",
			"organization",
			"procurement_class",
			"method",
			"closing_datetime",
		],
		order_by="closing_datetime asc",
	)

	# Fetch human-readable Organization names in bulk (avoiding N+1 queries)
	org_ids = list({t.organization for t in tenders if t.organization})
	org_names = {}
	if org_ids:
		orgs = frappe.get_all(
			"Organization",
			filters={"name": ["in", org_ids]},
			fields=["name", "organization_name"],
		)
		org_names = {o.name: (o.organization_name or o.name) for o in orgs}

	for tender in tenders:
		tender.organization_display = org_names.get(tender.organization, tender.organization)
		tender.closes_in = format_closes_in(get_datetime(tender.closing_datetime), now)

	context.tenders = tenders
	context.title = "Open Public Tenders"


def format_closes_in(closing_dt, now_dt):
	delta = closing_dt - now_dt
	total_seconds = int(delta.total_seconds())
	if total_seconds <= 0:
		return "Closed"

	days = delta.days
	hours = (total_seconds % 86400) // 3600
	minutes = (total_seconds % 3600) // 60

	if days > 0:
		return f"{days}d {hours}h"
	if hours > 0:
		return f"{hours}h {minutes}m"
	return f"{minutes}m"
