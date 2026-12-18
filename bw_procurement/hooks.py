app_name = "bw_procurement"
app_title = "Bw Procurement"
app_publisher = "lawrence mmoloki"
app_description = "Buy & Sell All-In-One"
app_email = "lawmmoloki@gmail.com"
app_license = "mit"


fixtures = [
    {"dt": "Category Code"},
    {
        "dt": "Role",
        "filters": [
            [
                "name",
                "in",
                [
                    "Procurement Officer",
                    "Bidder",
                    "Evaluator",
                    "Accounting Officer",
                    "Finance Officer",
                ],
            ]
        ],
    },
    {"dt": "Workflow"},
    {"dt": "Workflow State"},
    {"dt": "Workflow Action Master"},
    {"dt": "Notification", "filters": [["module", "=", "Tendering"]]},
]



permission_query_conditions = {
    "Bid": "bw_procurement.permissions.bid_query_conditions"
}
has_permission = {
    "Bid": "bw_procurement.permissions.bid_has_permission",
    "File": "bw_procurement.permissions.file_has_permission"
}


scheduler_events = {
    "hourly": [
        "bw_procurement.tasks.close_expired_tenders"
    ],
    "daily": [
        "bw_procurement.tasks.check_ready_for_contract",
        "bw_procurement.tasks.check_overdue_complaints",
        "bw_procurement.tasks.check_vault_document_expiry",
        "bw_procurement.tasks.send_tender_subscription_alerts",
        "bw_procurement.tasks.check_overdue_payment_certificates",
        "bw_procurement.tasks.check_technical_publish_due"
    ]
}


# Apps
# ------------------

# required_apps = []

# Each item in the list will be shown as an app in the apps page
# add_to_apps_screen = [
# 	{
# 		"name": "bw_procurement",
# 		"logo": "/assets/bw_procurement/logo.png",
# 		"title": "Bw Procurement",
# 		"route": "/bw_procurement",
# 		"has_permission": "bw_procurement.api.permission.has_app_permission",
# 	}
# ]

# The dock, the rail down the left of the desk, is a document rather than a hook. Author it in
# Manage Dock on a developer-mode site and press Export to App, and it is written to
# `bw_procurement/dock/bw_procurement/bw_procurement.json` for git to carry. An app that ships none has no
# rail: its sidebar gets a switcher in the header instead.
#
# A companion app, one that extends a host app rather than standing on its own, says so with
# `mount_on` on that same record, and its entries are appended to the host's rail. Mounting keeps
# the companion off the apps screen, so it takes precedence over any add_to_apps_screen above.

# Includes in <head>
# ------------------

# include js, css files in header of desk.html
# app_include_css = "/assets/bw_procurement/css/bw_procurement.css"
# app_include_js = "/assets/bw_procurement/js/bw_procurement.js"

# include js, css files in header of web template
# web_include_css = "/assets/bw_procurement/css/bw_procurement.css"
# web_include_js = "/assets/bw_procurement/js/bw_procurement.js"

# include custom scss in every website theme (without file extension ".scss")
# website_theme_scss = "bw_procurement/public/scss/website"

# include js, css files in header of web form
# webform_include_js = {"doctype": "public/js/doctype.js"}
# webform_include_css = {"doctype": "public/css/doctype.css"}

# include js in page
# page_js = {"page" : "public/js/file.js"}

# include js in doctype views
# doctype_js = {"doctype" : "public/js/doctype.js"}
# doctype_list_js = {"doctype" : "public/js/doctype_list.js"}
# doctype_kanban_js = {"doctype" : "public/js/doctype_kanban.js"}
# doctype_tree_js = {"doctype" : "public/js/doctype_tree.js"}
# doctype_calendar_js = {"doctype" : "public/js/doctype_calendar.js"}

# Svg Icons
# ------------------
# include app icons in desk
# app_include_icons = "bw_procurement/public/icons.svg"

# Home Pages
# ----------

# application home page (will override Website Settings)
# home_page = "login"

# website user home page (by Role)
# role_home_page = {
# 	"Role": "home_page"
# }

# Generators
# ----------

# automatically create page for each record of this doctype
# website_generators = ["Web Page"]

# automatically load and sync documents of this doctype from downstream apps
# importable_doctypes = [doctype_1]

# Jinja
# ----------

# add methods and filters to jinja environment
# jinja = {
# 	"methods": "bw_procurement.utils.jinja_methods",
# 	"filters": "bw_procurement.utils.jinja_filters"
# }

# Installation
# ------------

# before_install = "bw_procurement.install.before_install"
# after_install = "bw_procurement.install.after_install"

# Uninstallation
# ------------

# before_uninstall = "bw_procurement.uninstall.before_uninstall"
# after_uninstall = "bw_procurement.uninstall.after_uninstall"

# Integration Setup
# ------------------
# To set up dependencies/integrations with other apps
# Name of the app being installed is passed as an argument

# before_app_install = "bw_procurement.utils.before_app_install"
# after_app_install = "bw_procurement.utils.after_app_install"

# Integration Cleanup
# -------------------
# To clean up dependencies/integrations with other apps
# Name of the app being uninstalled is passed as an argument

# before_app_uninstall = "bw_procurement.utils.before_app_uninstall"
# after_app_uninstall = "bw_procurement.utils.after_app_uninstall"

# Build
# ------------------
# To hook into the build process

# after_build = "bw_procurement.build.after_build"

# To hook into the build process of other apps
# The list of apps being built is passed as an argument

# after_app_build = "bw_procurement.build.after_app_build"

# Desk Notifications
# ------------------
# See frappe.core.notifications.get_notification_config

# notification_config = "bw_procurement.notifications.get_notification_config"

# Awesome Bar
# -----------
# Extra search results: list of dicts with label, description, route, index.
# route: ["List", "ToDo"], "/desk/docs/some/page", or "https://example.com"
# awesomebar_search = ["bw_procurement.search.awesomebar_results"]

# Permissions
# -----------
# Permissions evaluated in scripted ways

# permission_query_conditions = {
# 	"Event": "frappe.desk.doctype.event.event.get_permission_query_conditions",
# }
#
# has_permission = {
# 	"Event": "frappe.desk.doctype.event.event.has_permission",
# }

# Document Events
# ---------------
# Hook on document methods and events

# doc_events = {
# 	"*": {
# 		"on_update": "method",
# 		"on_cancel": "method",
# 		"on_trash": "method"
# 	}
# }

# Scheduled Tasks
# ---------------

# scheduler_events = {
# 	"all": [
# 		"bw_procurement.tasks.all"
# 	],
# 	"daily": [
# 		"bw_procurement.tasks.daily"
# 	],
# 	"hourly": [
# 		"bw_procurement.tasks.hourly"
# 	],
# 	"weekly": [
# 		"bw_procurement.tasks.weekly"
# 	],
# 	"monthly": [
# 		"bw_procurement.tasks.monthly"
# 	],
# }

# Testing
# -------

# before_tests = "bw_procurement.install.before_tests"

# Extend DocType Class
# ------------------------------
#
# Specify custom mixins to extend the standard doctype controller.
# extend_doctype_class = {
# 	"Task": "bw_procurement.custom.task.CustomTaskMixin"
# }

# Overriding Methods
# ------------------------------
#
# override_whitelisted_methods = {
# 	"frappe.desk.doctype.event.event.get_events": "bw_procurement.event.get_events"
# }
#
# each overriding function accepts a `data` argument;
# generated from the base implementation of the doctype dashboard,
# along with any modifications made in other Frappe apps
# override_doctype_dashboards = {
# 	"Task": "bw_procurement.task.get_dashboard_data"
# }

# exempt linked doctypes from being automatically cancelled
#
# auto_cancel_exempted_doctypes = ["Auto Repeat"]

# Ignore links to specified DocTypes when deleting documents
# -----------------------------------------------------------

# ignore_links_on_delete = ["Communication", "ToDo"]

# Request Events
# ----------------
# before_request = ["bw_procurement.utils.before_request"]
# after_request = ["bw_procurement.utils.after_request"]

# Job Events
# ----------
# before_job = ["bw_procurement.utils.before_job"]
# after_job = ["bw_procurement.utils.after_job"]

# User Data Protection
# --------------------

# user_data_fields = [
# 	{
# 		"doctype": "{doctype_1}",
# 		"filter_by": "{filter_by}",
# 		"redact_fields": ["{field_1}", "{field_2}"],
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_2}",
# 		"filter_by": "{filter_by}",
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_3}",
# 		"strict": False,
# 	},
# 	{
# 		"doctype": "{doctype_4}"
# 	}
# ]

# Authentication and authorization
# --------------------------------

# auth_hooks = [
# 	"bw_procurement.auth.validate"
# ]

# on_social_login = "bw_procurement.auth.on_social_login"

# Automatically update python controller files with type annotations for this app.
# export_python_type_annotations = True

# default_log_clearing_doctypes = {
# 	"Logging DocType Name": 30  # days to retain logs
# }

# Translation
# ------------
# List of apps whose translatable strings should be excluded from this app's translations.
# ignore_translatable_strings_from = []


doc_events = {
    "Tender": {
        "on_update": "bw_procurement.tasks.invalidate_tenders_cache",
        "on_trash": "bw_procurement.tasks.invalidate_tenders_cache",
    },
    "Version": {
        "before_insert": "bw_procurement.permissions.mask_unopened_bid_version",
    },
    "Organization": {
        "on_update": "bw_procurement.tasks.invalidate_tenders_cache",
    },
}
