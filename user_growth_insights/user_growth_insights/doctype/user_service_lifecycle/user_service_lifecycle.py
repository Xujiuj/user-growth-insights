from __future__ import annotations

import frappe
from frappe.model.document import Document
from frappe.utils import flt


class UserServiceLifecycle(Document):
    def validate(self):
        self._normalize_defaults()
        self._validate_amounts()
        self._validate_churn_fields()
        self._set_business_key()

    def _normalize_defaults(self):
        self.tenant_id = self.tenant_id or "default"
        self.service_code = self.service_code or "UGI"
        self.environment = self.environment or "production"
        self.data_source = self.data_source or "production"
        self.metric_version = self.metric_version or "v1"
        self.service_relation_key = self.service_relation_key or f"{self.customer_id}:{self.service_code}"

    def _validate_amounts(self):
        if flt(self.mrr) < 0:
            frappe.throw("MRR 变化不能为负数，请通过事件类型表达流失或降级。")

        if flt(self.seat_count) < 0:
            frappe.throw("席位变化不能为负数，请通过事件类型表达流失或降级。")

    def _validate_churn_fields(self):
        if self.event_type not in {"Churn", "Downgrade", "流失", "降级"}:
            self.loss_reason = ""

        if self.data_source == "mock" and self.environment == "production":
            frappe.throw("样本数据不能保存到生产环境。")

        if self.data_source == "mock" and not self.mock_batch_id:
            frappe.throw("样本数据需要填写批次编号。")

    def _set_business_key(self):
        if self.event_business_key:
            return

        stable_parts = [
            self.tenant_id,
            self.service_relation_key,
            self.event_type,
            str(self.event_date),
            self.mock_batch_id or "manual",
        ]
        self.event_business_key = "|".join(stable_parts)
