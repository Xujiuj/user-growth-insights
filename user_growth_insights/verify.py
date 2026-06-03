from __future__ import annotations

import frappe

from user_growth_insights.analytics import get_growth_snapshot


def runtime_status():
    snapshot = get_growth_snapshot({"environment": "demo"})
    return {
        "lifecycle_count": frappe.db.count("User Service Lifecycle"),
        "page_exists": bool(frappe.db.exists("Page", "user-growth-dashboard")),
        "report_exists": bool(frappe.db.exists("Report", "User Growth Report")),
        "snapshot_events": snapshot["metrics"]["total_events"],
        "snapshot_current": snapshot["metrics"]["current_customers"],
    }
