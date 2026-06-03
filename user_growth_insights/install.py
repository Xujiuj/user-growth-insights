import frappe

from user_growth_insights.mock_data import seed_mock_lifecycle_data


def after_install():
    seed_mock_lifecycle_data()
    frappe.db.commit()

