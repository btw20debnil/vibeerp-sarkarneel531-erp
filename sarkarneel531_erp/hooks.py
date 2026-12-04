app_name = "sarkarneel531_erp"
app_title = "Sarkarneel531 Erp"
app_publisher = "Neel Sarkar"
app_description = "Neel Sarkar customisations"
app_email = "sarkarneel531@gmail.com"
app_license = "mit"

# Apps
# ------------------

# required_apps = []

# Each item in the list will be shown as an app in the apps page
# add_to_apps_screen = [
# 	{
# 		"name": "sarkarneel531_erp",
# 		"logo": "/assets/sarkarneel531_erp/logo.png",
# 		"title": "Sarkarneel531 Erp",
# 		"route": "/sarkarneel531_erp",
# 		"has_permission": "sarkarneel531_erp.api.permission.has_app_permission",
# 	}
# ]

# The dock, the rail down the left of the desk, is a document rather than a hook. Author it in
# Manage Dock on a developer-mode site and press Export to App, and it is written to
# `sarkarneel531_erp/dock/sarkarneel531_erp/sarkarneel531_erp.json` for git to carry. An app that ships none has no
# rail: its sidebar gets a switcher in the header instead.
#
# A companion app, one that extends a host app rather than standing on its own, says so with
# `mount_on` on that same record, and its entries are appended to the host's rail. Mounting keeps
# the companion off the apps screen, so it takes precedence over any add_to_apps_screen above.

# Includes in <head>
# ------------------

# include js, css files in header of desk.html
# app_include_css = "/assets/sarkarneel531_erp/css/sarkarneel531_erp.css"
# app_include_js = "/assets/sarkarneel531_erp/js/sarkarneel531_erp.js"

# include js, css files in header of web template
# web_include_css = "/assets/sarkarneel531_erp/css/sarkarneel531_erp.css"
# web_include_js = "/assets/sarkarneel531_erp/js/sarkarneel531_erp.js"

# include custom scss in every website theme (without file extension ".scss")
# website_theme_scss = "sarkarneel531_erp/public/scss/website"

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
# app_include_icons = "sarkarneel531_erp/public/icons.svg"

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
# 	"methods": "sarkarneel531_erp.utils.jinja_methods",
# 	"filters": "sarkarneel531_erp.utils.jinja_filters"
# }

# Installation
# ------------

# before_install = "sarkarneel531_erp.install.before_install"
# after_install = "sarkarneel531_erp.install.after_install"

# Uninstallation
# ------------

# before_uninstall = "sarkarneel531_erp.uninstall.before_uninstall"
# after_uninstall = "sarkarneel531_erp.uninstall.after_uninstall"

# Integration Setup
# ------------------
# To set up dependencies/integrations with other apps
# Name of the app being installed is passed as an argument

# before_app_install = "sarkarneel531_erp.utils.before_app_install"
# after_app_install = "sarkarneel531_erp.utils.after_app_install"

# Integration Cleanup
# -------------------
# To clean up dependencies/integrations with other apps
# Name of the app being uninstalled is passed as an argument

# before_app_uninstall = "sarkarneel531_erp.utils.before_app_uninstall"
# after_app_uninstall = "sarkarneel531_erp.utils.after_app_uninstall"

# Build
# ------------------
# To hook into the build process

# after_build = "sarkarneel531_erp.build.after_build"

# To hook into the build process of other apps
# The list of apps being built is passed as an argument

# after_app_build = "sarkarneel531_erp.build.after_app_build"

# Desk Notifications
# ------------------
# See frappe.core.notifications.get_notification_config

# notification_config = "sarkarneel531_erp.notifications.get_notification_config"

# Awesome Bar
# -----------
# Extra search results: list of dicts with label, description, route, index.
# route: ["List", "ToDo"], "/desk/docs/some/page", or "https://example.com"
# awesomebar_search = ["sarkarneel531_erp.search.awesomebar_results"]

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
# 		"sarkarneel531_erp.tasks.all"
# 	],
# 	"daily": [
# 		"sarkarneel531_erp.tasks.daily"
# 	],
# 	"hourly": [
# 		"sarkarneel531_erp.tasks.hourly"
# 	],
# 	"weekly": [
# 		"sarkarneel531_erp.tasks.weekly"
# 	],
# 	"monthly": [
# 		"sarkarneel531_erp.tasks.monthly"
# 	],
# }

# Testing
# -------

# before_tests = "sarkarneel531_erp.install.before_tests"

# Extend DocType Class
# ------------------------------
#
# Specify custom mixins to extend the standard doctype controller.
# extend_doctype_class = {
# 	"Task": "sarkarneel531_erp.custom.task.CustomTaskMixin"
# }

# Overriding Methods
# ------------------------------
#
# override_whitelisted_methods = {
# 	"frappe.desk.doctype.event.event.get_events": "sarkarneel531_erp.event.get_events"
# }
#
# each overriding function accepts a `data` argument;
# generated from the base implementation of the doctype dashboard,
# along with any modifications made in other Frappe apps
# override_doctype_dashboards = {
# 	"Task": "sarkarneel531_erp.task.get_dashboard_data"
# }

# exempt linked doctypes from being automatically cancelled
#
# auto_cancel_exempted_doctypes = ["Auto Repeat"]

# Ignore links to specified DocTypes when deleting documents
# -----------------------------------------------------------

# ignore_links_on_delete = ["Communication", "ToDo"]

# Request Events
# ----------------
# before_request = ["sarkarneel531_erp.utils.before_request"]
# after_request = ["sarkarneel531_erp.utils.after_request"]

# Job Events
# ----------
# before_job = ["sarkarneel531_erp.utils.before_job"]
# after_job = ["sarkarneel531_erp.utils.after_job"]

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
# 	"sarkarneel531_erp.auth.validate"
# ]

# on_social_login = "sarkarneel531_erp.auth.on_social_login"

# Automatically update python controller files with type annotations for this app.
# export_python_type_annotations = True

# default_log_clearing_doctypes = {
# 	"Logging DocType Name": 30  # days to retain logs
# }

# Translation
# ------------
# List of apps whose translatable strings should be excluded from this app's translations.
# ignore_translatable_strings_from = []



# Added by Viberp: setup that every site with this app gets.
after_install = "sarkarneel531_erp.setup.install.after_migrate"
after_migrate = "sarkarneel531_erp.setup.install.after_migrate"


# --- Viberp ready-made parts (installed by code; edit the parts, not this section) ---
def _vp_list(v):
    return [v] if isinstance(v, str) else list(v or [])


def _vp_add(have, *more):
    out = _vp_list(have)
    return out + [m for m in more if m not in out]


try:
    after_install
except NameError:
    after_install = []
try:
    after_migrate
except NameError:
    after_migrate = []
try:
    doc_events
except NameError:
    doc_events = {}
try:
    doctype_js
except NameError:
    doctype_js = {}
after_install = _vp_add(after_install, *['sarkarneel531_erp.vibe_parts.item_alias.setup', 'sarkarneel531_erp.vibe_parts.walk_in.setup'])
after_migrate = _vp_add(after_migrate, *['sarkarneel531_erp.vibe_parts.item_alias.setup', 'sarkarneel531_erp.vibe_parts.walk_in.setup'])
doc_events = {k: dict(v) for k, v in (doc_events or {}).items()}
for _dt, _ev, _fn in [('Item', 'validate', 'sarkarneel531_erp.vibe_parts.item_alias.fill'), ('POS Profile', 'validate', 'sarkarneel531_erp.vibe_parts.walk_in.on_profile'), ('POS Invoice', 'before_validate', 'sarkarneel531_erp.vibe_parts.walk_in.on_invoice'), ('Sales Invoice', 'before_validate', 'sarkarneel531_erp.vibe_parts.walk_in.on_invoice')]:
    doc_events.setdefault(_dt, {})[_ev] = _vp_add(doc_events.get(_dt, {}).get(_ev), _fn)
doctype_js = dict(doctype_js or {})
for _dt, _path in [('Quotation', 'public/js/vibe_item_alias.js'), ('Sales Order', 'public/js/vibe_item_alias.js'), ('Delivery Note', 'public/js/vibe_item_alias.js'), ('Sales Invoice', 'public/js/vibe_item_alias.js'), ('POS Invoice', 'public/js/vibe_item_alias.js'), ('Purchase Order', 'public/js/vibe_item_alias.js'), ('Purchase Receipt', 'public/js/vibe_item_alias.js'), ('Purchase Invoice', 'public/js/vibe_item_alias.js'), ('Quotation', 'public/js/vibe_stock_query.js'), ('Sales Order', 'public/js/vibe_stock_query.js'), ('Delivery Note', 'public/js/vibe_stock_query.js'), ('Sales Invoice', 'public/js/vibe_stock_query.js'), ('POS Invoice', 'public/js/vibe_stock_query.js'), ('Purchase Order', 'public/js/vibe_stock_query.js'), ('Purchase Receipt', 'public/js/vibe_stock_query.js'), ('Purchase Invoice', 'public/js/vibe_stock_query.js'), ('Stock Entry', 'public/js/vibe_stock_query.js'), ('Material Request', 'public/js/vibe_stock_query.js'), ('Payment Entry', 'public/js/vibe_stock_query.js'), ('Journal Entry', 'public/js/vibe_stock_query.js')]:
    doctype_js[_dt] = _vp_add(doctype_js.get(_dt), _path)
# --- end of Viberp ready-made parts ---


# --- RG Spare full change: POS closing, sales entry screen, enter key ---
doc_events = {k: dict(v) for k, v in (doc_events or {}).items()}
for _dt, _ev, _fn in [
    ("POS Closing Entry", "validate", "sarkarneel531_erp.vibe_parts.pos_closing.validate"),
    ("POS Closing Entry", "on_submit", "sarkarneel531_erp.vibe_parts.pos_closing.on_submit"),
]:
    doc_events.setdefault(_dt, {})[_ev] = _vp_add(doc_events.get(_dt, {}).get(_ev), _fn)
doctype_js = dict(doctype_js or {})
# vibe_enter_key.js and vibe_item_alias.js for Stock Entry etc. load once, through app_include_js below
for _dt, _path in [("Sales Invoice", "public/js/vibe_sales_entry.js")]:
    doctype_js[_dt] = _vp_add(doctype_js.get(_dt), _path)

# --- Alias panel, Stock Query, no tax on screens ---
try:
    app_include_js
except NameError:
    app_include_js = []
try:
    app_include_css
except NameError:
    app_include_css = []
app_include_js = _vp_add(
    app_include_js,
    "/assets/sarkarneel531_erp/js/vibe_item_alias.js",
    "/assets/sarkarneel531_erp/js/vibe_stock_query.js",
    "/assets/sarkarneel531_erp/js/vibe_enter_key.js",
    "/assets/sarkarneel531_erp/js/vibe_no_tax.js",
)
app_include_css = _vp_add(app_include_css, "/assets/sarkarneel531_erp/css/vibe_no_tax.css")
try:
    permission_query_conditions
except NameError:
    permission_query_conditions = {}
try:
    has_permission
except NameError:
    has_permission = {}
permission_query_conditions = dict(permission_query_conditions or {})
permission_query_conditions["Item Price"] = "sarkarneel531_erp.vibe_parts.cost_guard.item_price_conditions"
has_permission = dict(has_permission or {})
has_permission["Item Price"] = "sarkarneel531_erp.vibe_parts.cost_guard.item_price_has_permission"
for _dt, _ev, _fn in [
    ("User", "validate", "sarkarneel531_erp.vibe_parts.cost_guard.apply_role_profile"),
    ("Sales Invoice", "before_validate", "sarkarneel531_erp.vibe_parts.item_alias.carry_billed_as"),
    ("POS Invoice", "before_validate", "sarkarneel531_erp.vibe_parts.item_alias.pos_billed_as_from_map"),
    ("Sales Invoice", "before_validate", "sarkarneel531_erp.vibe_parts.item_alias.pos_billed_as_from_map"),
    ("Sales Invoice", "before_save", "sarkarneel531_erp.vibe_parts.item_alias.pos_billed_as_from_map"),
    ("POS Invoice", "before_save", "sarkarneel531_erp.vibe_parts.item_alias.pos_billed_as_from_map"),
]:
    doc_events.setdefault(_dt, {})[_ev] = _vp_add(doc_events.get(_dt, {}).get(_ev), _fn)
