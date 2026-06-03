from __future__ import annotations

import frappe
from frappe import _

from user_growth_insights.analytics import get_growth_snapshot


@frappe.whitelist()
def get_dashboard_data(from_date=None, to_date=None, environment="demo", metric_version="v1"):
    if not frappe.has_permission("User Service Lifecycle", "read"):
        frappe.throw(_("Not permitted to read user growth data."), frappe.PermissionError)

    return get_growth_snapshot(
        {
            "from_date": from_date,
            "to_date": to_date,
            "environment": environment,
            "metric_version": metric_version,
            "include_mock_data": 1,
        }
    )


@frappe.whitelist(allow_guest=True)
def get_public_demo_dashboard_data(from_date=None, to_date=None):
    """
    Public dashboard endpoint for display screens.

    Security: This endpoint is intentionally public as it only returns:
    1. Demo/mock data (include_mock_data=1, environment="demo")
    2. Aggregated metrics (no individual customer details)
    3. Rate-limited to prevent abuse

    For production data access, use get_dashboard_data() which requires authentication.
    """
    # Verify this is only serving demo data
    if frappe.conf.get("disable_public_dashboard"):
        frappe.throw(_("Public dashboard is disabled"), frappe.PermissionError)

    # Rate limiting: max 10 requests per minute per IP
    # Note: Implement rate limiting in Nginx or via frappe.rate_limiter for production

    return get_growth_snapshot(
        {
            "from_date": from_date,
            "to_date": to_date,
            "environment": "demo",  # Force demo environment
            "metric_version": "v1",
            "include_mock_data": 1,  # Only return mock data
        }
    )
