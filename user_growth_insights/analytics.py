from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Any

import frappe
from frappe.utils import add_months, flt, getdate, now, nowdate


DOCTYPE = "User Service Lifecycle"
ACTIVATION_EVENTS = {"Activation", "Reactivation", "Renewal", "Upgrade", "开通", "重新开通", "续约", "升级"}
CHURN_EVENTS = {"Churn", "Downgrade", "流失", "降级"}

DISPLAY_LABELS = {
    "Activation": "开通",
    "Churn": "流失",
    "Reactivation": "重新开通",
    "Renewal": "续约",
    "Upgrade": "升级",
    "Downgrade": "降级",
    "East China": "华东",
    "North China": "华北",
    "South China": "华南",
    "Southwest": "西南",
    "Central China": "华中",
    "Northwest": "西北",
    "Website": "官网线索",
    "Sales Sourced": "销售拓展",
    "Partner": "渠道伙伴",
    "Event": "市场活动",
    "Content": "内容转化",
    "Referral": "客户转介绍",
    "Starter": "基础版",
    "Growth": "增长版",
    "Business": "商业版",
    "Enterprise": "企业版",
    "Price Sensitivity": "价格敏感",
    "Need Changed": "需求变化",
    "Competitor Migration": "迁移竞品",
    "Service Experience": "服务体验",
    "Project Ended": "项目结束",
    "Budget Frozen": "预算冻结",
    "Unspecified": "未标注",
    "Shanghai": "上海",
    "Hangzhou": "杭州",
    "Nanjing": "南京",
    "Suzhou": "苏州",
    "Ningbo": "宁波",
    "Beijing": "北京",
    "Tianjin": "天津",
    "Qingdao": "青岛",
    "Jinan": "济南",
    "Shijiazhuang": "石家庄",
    "Guangzhou": "广州",
    "Shenzhen": "深圳",
    "Xiamen": "厦门",
    "Foshan": "佛山",
    "Zhuhai": "珠海",
    "Chengdu": "成都",
    "Chongqing": "重庆",
    "Kunming": "昆明",
    "Guiyang": "贵阳",
    "Nanning": "南宁",
    "Wuhan": "武汉",
    "Changsha": "长沙",
    "Zhengzhou": "郑州",
    "Nanchang": "南昌",
    "Hefei": "合肥",
    "Xi'an": "西安",
    "Lanzhou": "兰州",
    "Yinchuan": "银川",
    "Urumqi": "乌鲁木齐",
    "Xining": "西宁",
}


@dataclass
class GrowthFilters:
    from_date: str
    to_date: str
    tenant_id: str | None = None
    environment: str = "demo"
    metric_version: str = "v1"
    region: str | None = None
    plan: str | None = None
    channel: str | None = None
    service_code: str | None = None
    include_mock_data: bool = True


def normalize_filters(filters: dict | None = None) -> GrowthFilters:
    source = frappe._dict(filters or {})
    return GrowthFilters(
        from_date=source.get("from_date") or add_months(nowdate(), -12),
        to_date=source.get("to_date") or nowdate(),
        tenant_id=source.get("tenant_id"),
        environment=source.get("environment") or "demo",
        metric_version=source.get("metric_version") or "v1",
        region=source.get("region"),
        plan=source.get("plan"),
        channel=source.get("channel"),
        service_code=source.get("service_code"),
        include_mock_data=bool(int(source.get("include_mock_data", 1))),
    )


def get_growth_snapshot(filters: dict | None = None) -> dict[str, Any]:
    contract = normalize_filters(filters)
    rows = get_lifecycle_rows(contract)
    trend = _build_monthly_trend(rows)
    breakdowns = _build_breakdowns(rows)
    metrics = _build_metrics(trend, rows)
    risks = _build_risks(metrics, breakdowns)

    return {
        "filters": contract.__dict__,
        "range": {"from_date": contract.from_date, "to_date": contract.to_date},
        "metric_version": contract.metric_version,
        "environment": contract.environment,
        "last_updated": now(),
        "status": _build_status(rows, contract),
        "metrics": metrics,
        "trend": trend,
        "breakdowns": breakdowns,
        "risks": risks,
        "latest_events": _latest_events(rows),
    }


def get_lifecycle_rows(filters: GrowthFilters) -> list[frappe._dict]:
    conditions = ["event_date between %(from_date)s and %(to_date)s"]
    params = filters.__dict__.copy()

    if filters.tenant_id:
        conditions.append("tenant_id = %(tenant_id)s")
    if filters.environment:
        conditions.append("environment = %(environment)s")
    if filters.metric_version:
        conditions.append("metric_version = %(metric_version)s")
    if filters.region:
        conditions.append("region = %(region)s")
    if filters.plan:
        conditions.append("plan = %(plan)s")
    if filters.channel:
        conditions.append("channel = %(channel)s")
    if filters.service_code:
        conditions.append("service_code = %(service_code)s")
    if not filters.include_mock_data:
        conditions.append("data_source != 'mock'")

    return frappe.db.sql(
        f"""
        select
            name,
            tenant_id,
            customer_id,
            customer_name,
            service_relation_key,
            event_type,
            event_date,
            region,
            city,
            service_code,
            plan,
            channel,
            industry,
            mrr,
            seat_count,
            loss_reason,
            environment,
            data_source,
            mock_batch_id,
            metric_version
        from `tabUser Service Lifecycle`
        where {" and ".join(conditions)}
        order by event_date asc, creation asc
        """,
        params,
        as_dict=True,
    )


def _build_monthly_trend(rows: list[frappe._dict]) -> list[dict[str, Any]]:
    monthly = defaultdict(
        lambda: {
            "new": 0,
            "churn": 0,
            "reactivation": 0,
            "new_mrr": 0.0,
            "churn_mrr": 0.0,
            "seat_delta": 0,
        }
    )

    for row in rows:
        month = _month_label(row.event_date)
        mrr = flt(row.mrr)
        seats = int(row.seat_count or 0)
        if row.event_type in ACTIVATION_EVENTS:
            monthly[month]["new"] += 1
            monthly[month]["new_mrr"] += mrr
            monthly[month]["seat_delta"] += seats
            if row.event_type in {"Reactivation", "重新开通"}:
                monthly[month]["reactivation"] += 1
        elif row.event_type in CHURN_EVENTS:
            monthly[month]["churn"] += 1
            monthly[month]["churn_mrr"] += mrr
            monthly[month]["seat_delta"] -= seats

    active = 0
    active_mrr = 0.0
    trend = []
    for month in sorted(monthly):
        item = monthly[month]
        net = item["new"] - item["churn"]
        net_mrr = item["new_mrr"] - item["churn_mrr"]
        opening_active = max(active, 0)
        active = max(active + net, 0)
        active_mrr = max(active_mrr + net_mrr, 0)
        denominator = max(opening_active + item["new"], 1)
        trend.append(
            {
                "month": month,
                "new": item["new"],
                "churn": item["churn"],
                "reactivation": item["reactivation"],
                "net": net,
                "new_mrr": item["new_mrr"],
                "churn_mrr": item["churn_mrr"],
                "net_mrr": net_mrr,
                "opening_active": opening_active,
                "closing_active": active,
                "ending_mrr": active_mrr,
                "churn_rate": item["churn"] / denominator * 100,
                "seat_delta": item["seat_delta"],
            }
        )
    return trend


def _build_breakdowns(rows: list[frappe._dict]) -> dict[str, list[dict[str, Any]]]:
    region = defaultdict(_counter)
    plan = defaultdict(_counter)
    channel = defaultdict(_counter)
    city = defaultdict(_counter)
    industry = defaultdict(_counter)
    loss = defaultdict(int)

    for row in rows:
        for bucket, key in (
            (region, row.region),
            (plan, row.plan),
            (channel, row.channel),
            (city, row.city),
            (industry, row.industry),
        ):
            _apply_event(bucket[key], row)
        if row.event_type in CHURN_EVENTS:
            loss[row.loss_reason or "Unspecified"] += 1

    return {
        "regions": _sorted_counters(region, "net"),
        "plans": _sorted_counters(plan, "net_mrr"),
        "channels": _sorted_counters(channel, "new"),
        "cities": _sorted_counters(city, "net")[:10],
        "industries": _sorted_counters(industry, "net")[:8],
        "loss_reasons": [
            {"name": display_label(key), "raw_name": key, "value": value}
            for key, value in sorted(loss.items(), key=lambda item: item[1], reverse=True)
        ],
    }


def _build_metrics(trend: list[dict[str, Any]], rows: list[frappe._dict]) -> dict[str, Any]:
    total_new = sum(item["new"] for item in trend)
    total_churn = sum(item["churn"] for item in trend)
    total_net = sum(item["net"] for item in trend)
    total_new_mrr = sum(item["new_mrr"] for item in trend)
    total_churn_mrr = sum(item["churn_mrr"] for item in trend)
    total_net_mrr = sum(item["net_mrr"] for item in trend)
    current_customers = trend[-1]["closing_active"] if trend else 0
    current_mrr = trend[-1]["ending_mrr"] if trend else 0
    churn_rate = total_churn / max(total_new, 1) * 100

    return {
        "current_customers": current_customers,
        "current_mrr": current_mrr,
        "total_events": len(rows),
        "total_new": total_new,
        "total_churn": total_churn,
        "net_growth": total_net,
        "new_mrr": total_new_mrr,
        "churn_mrr": total_churn_mrr,
        "net_mrr": total_net_mrr,
        "churn_rate": churn_rate,
    }


def _build_risks(metrics: dict[str, Any], breakdowns: dict[str, list[dict[str, Any]]]) -> list[dict[str, str]]:
    risks = []
    if metrics["net_growth"] < 0:
        risks.append(
            {
                "level": "negative",
                "title": "净增长转负",
                "detail": f"所选周期内服务关系净变化为 {metrics['net_growth']}。",
                "action": "优先复盘高流失套餐，并触发客户挽留跟进。",
            }
        )
    if metrics["churn_rate"] >= 25:
        risks.append(
            {
                "level": "warning",
                "title": "流失率偏高",
                "detail": f"所选周期流失率达到 {metrics['churn_rate']:.1f}%。",
                "action": "在下一轮续约前，按渠道和流失原因拆分排查。",
            }
        )

    weak_region = next((item for item in breakdowns["regions"] if item["net"] < 0), None)
    if weak_region:
        risks.append(
            {
                "level": "warning",
                "title": f"{weak_region['name']} 需要关注",
                "detail": f"该区域净增长 {weak_region['net']}，流失事件 {weak_region['churn']} 起。",
                "action": "在报表中打开该区域 cohort 做进一步拆解。",
            }
        )

    if not risks:
        risks.append(
            {
                "level": "positive",
                "title": "增长底盘稳定",
                "detail": "当前窗口未发现显著流失集中风险。",
                "action": "继续关注渠道效率和 MRR 结构变化。",
            }
        )
    return risks[:3]


def _build_status(rows: list[frappe._dict], filters: GrowthFilters) -> dict[str, Any]:
    return {
        "state": "ready" if rows else "empty",
        "label": "就绪" if rows else "暂无生命周期事件",
        "is_mock": filters.environment != "production" or any(row.data_source == "mock" for row in rows),
        "row_count": len(rows),
    }


def _latest_events(rows: list[frappe._dict]) -> list[dict[str, Any]]:
    return [
        {
            "name": row.name,
            "customer_name": _display_customer_name(row),
            "event_type": row.event_type,
            "event_type_label": display_label(row.event_type),
            "event_date": row.event_date,
            "region": display_label(row.region),
            "city": display_label(row.city),
            "plan": display_label(row.plan),
            "channel": display_label(row.channel),
            "mrr": flt(row.mrr),
            "data_source": row.data_source,
        }
        for row in rows[-10:][::-1]
    ]


def _counter() -> dict[str, Any]:
    return {"new": 0, "churn": 0, "net": 0, "new_mrr": 0.0, "churn_mrr": 0.0, "net_mrr": 0.0}


def _apply_event(target: dict[str, Any], row: frappe._dict):
    mrr = flt(row.mrr)
    if row.event_type in ACTIVATION_EVENTS:
        target["new"] += 1
        target["net"] += 1
        target["new_mrr"] += mrr
        target["net_mrr"] += mrr
    elif row.event_type in CHURN_EVENTS:
        target["churn"] += 1
        target["net"] -= 1
        target["churn_mrr"] += mrr
        target["net_mrr"] -= mrr


def _sorted_counters(source: dict[str, dict[str, Any]], sort_key: str) -> list[dict[str, Any]]:
    return [
        {"name": display_label(key), "raw_name": key, **value}
        for key, value in sorted(source.items(), key=lambda item: item[1].get(sort_key, 0), reverse=True)
    ]


def _month_label(value) -> str:
    event_date = getdate(value)
    return f"{event_date.year}-{event_date.month:02d}"


def display_label(value: str | None) -> str:
    if not value:
        return "--"
    return DISPLAY_LABELS.get(value, value)


def _display_customer_name(row: frappe._dict) -> str:
    tail = str(row.customer_id or row.name or "")[-4:]
    city = display_label(row.city)
    if row.event_type in CHURN_EVENTS:
        return f"{city}续约关注客户 {tail}"
    return f"{city}增长客户 {tail}"
