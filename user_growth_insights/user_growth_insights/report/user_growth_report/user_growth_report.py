from __future__ import annotations

from user_growth_insights.analytics import get_growth_snapshot


def execute(filters=None):
    snapshot = get_growth_snapshot(filters)
    data = build_report_rows(snapshot)
    return get_columns(), data, None, build_chart(data), build_summary(snapshot)


def get_columns():
    return [
        {"label": "月份", "fieldname": "month", "fieldtype": "Data", "width": 110},
        {"label": "新增开通", "fieldname": "new_customers", "fieldtype": "Int", "width": 90},
        {"label": "流失服务", "fieldname": "churned_customers", "fieldtype": "Int", "width": 90},
        {"label": "净增长", "fieldname": "net_growth", "fieldtype": "Int", "width": 110},
        {"label": "新增 MRR", "fieldname": "new_mrr", "fieldtype": "Currency", "width": 120},
        {"label": "流失 MRR", "fieldname": "churn_mrr", "fieldtype": "Currency", "width": 120},
        {"label": "净 MRR", "fieldname": "net_mrr", "fieldtype": "Currency", "width": 120},
        {"label": "流失率", "fieldname": "churn_rate", "fieldtype": "Percent", "width": 110},
        {"label": "期末开通数", "fieldname": "closing_active", "fieldtype": "Int", "width": 120},
        {"label": "席位净变化", "fieldname": "seat_delta", "fieldtype": "Int", "width": 100},
    ]


def build_report_rows(snapshot):
    return [
        {
            "month": item["month"],
            "new_customers": item["new"],
            "churned_customers": item["churn"],
            "net_growth": item["net"],
            "new_mrr": item["new_mrr"],
            "churn_mrr": item["churn_mrr"],
            "net_mrr": item["net_mrr"],
            "churn_rate": item["churn_rate"],
            "closing_active": item["closing_active"],
            "seat_delta": item["seat_delta"],
        }
        for item in snapshot["trend"]
    ]


def build_chart(data):
    return {
        "data": {
            "labels": [row["month"] for row in data],
            "datasets": [
                {"name": "新增开通", "chartType": "bar", "values": [row["new_customers"] for row in data]},
                {"name": "流失服务", "chartType": "bar", "values": [row["churned_customers"] for row in data]},
                {"name": "净增长", "chartType": "line", "values": [row["net_growth"] for row in data]},
            ],
        },
        "type": "axis-mixed",
        "height": 280,
        "colors": ["#2F9E59", "#B94A4A", "#C85F42"],
        "axisOptions": {"xAxisMode": "tick", "yAxisMode": "tick", "xIsSeries": 1},
        "barOptions": {"stacked": 0},
    }


def build_summary(snapshot):
    metrics = snapshot["metrics"]
    return [
        {"value": metrics["total_new"], "label": "新增开通合计", "datatype": "Int", "indicator": "Green"},
        {"value": metrics["total_churn"], "label": "流失服务合计", "datatype": "Int", "indicator": "Red"},
        {"value": metrics["net_growth"], "label": "净增长", "datatype": "Int", "indicator": "Blue"},
        {
            "value": metrics["net_mrr"],
            "label": "净 MRR",
            "datatype": "Currency",
            "indicator": "Green" if metrics["net_mrr"] >= 0 else "Red",
        },
        {"value": metrics["churn_rate"], "label": "流失率", "datatype": "Percent", "indicator": "Orange"},
    ]
