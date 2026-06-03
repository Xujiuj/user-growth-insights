import frappe


def execute():
    if not frappe.db.exists("DocType", "User Service Lifecycle"):
        return

    _add_index(["tenant_id", "event_date", "event_type"], "idx_ugi_lifecycle_date_type")
    _add_index(["tenant_id", "service_relation_key", "event_date"], "idx_ugi_lifecycle_relation_date")
    _add_index(["environment", "data_source", "event_date"], "idx_ugi_lifecycle_env_date")


def _add_index(fields, name):
    try:
        frappe.db.add_index("User Service Lifecycle", fields, name)
    except Exception:
        if frappe.conf.developer_mode:
            raise
