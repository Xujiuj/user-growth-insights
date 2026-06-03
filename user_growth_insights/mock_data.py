from __future__ import annotations

from datetime import date, timedelta

import frappe


DOCTYPE = "User Service Lifecycle"
MOCK_BATCH_ID = "UGI-DEMO-2026-01"

REGION_CITY = {
    "华东": ["上海", "杭州", "南京", "苏州", "宁波"],
    "华北": ["北京", "天津", "青岛", "济南", "石家庄"],
    "华南": ["广州", "深圳", "厦门", "佛山", "珠海"],
    "西南": ["成都", "重庆", "昆明", "贵阳", "南宁"],
    "华中": ["武汉", "长沙", "郑州", "南昌", "合肥"],
    "西北": ["西安", "兰州", "银川", "乌鲁木齐", "西宁"],
}

PLANS = ["基础版", "增长版", "商业版", "企业版"]
CHANNELS = ["官网线索", "销售拓展", "渠道伙伴", "市场活动", "内容转化", "客户转介绍"]
INDUSTRIES = ["教育", "制造", "零售", "金融", "医疗健康", "企业服务", "政府与公共事业"]
LOSS_REASONS = [
    "价格敏感",
    "需求变化",
    "迁移竞品",
    "服务体验",
    "项目结束",
    "预算冻结",
]

CUSTOMER_PREFIX = [
    "北辰",
    "川岚",
    "明和",
    "远图",
    "海岸",
    "铜杉",
    "青檀",
    "蓝峰",
    "石门",
    "棱格",
]


def seed_mock_lifecycle_data(force: bool = False) -> int:
    """Create deterministic demo lifecycle events for reports and dashboard previews."""
    if not frappe.db.exists("DocType", DOCTYPE):
        return 0

    if force:
        frappe.db.delete(DOCTYPE, {"mock_batch_id": MOCK_BATCH_ID})
    elif frappe.db.exists(DOCTYPE, {"mock_batch_id": MOCK_BATCH_ID}):
        return 0

    rows = _build_rows()
    for row in rows:
        doc = frappe.get_doc({"doctype": DOCTYPE, **row})
        doc.insert(ignore_permissions=True)

    return len(rows)


def _build_rows() -> list[dict]:
    rows: list[dict] = []
    today = date.today()
    start = _month_start(today) - timedelta(days=365)
    customer_no = 24000

    for month_index in range(13):
        month = _add_months(start, month_index)
        for region_index, (region, cities) in enumerate(REGION_CITY.items()):
            base_new = 7 + month_index + (region_index % 3) * 2
            churn_count = max(1, int(base_new * (0.11 + (region_index % 4) * 0.026)))

            for index in range(base_new):
                customer_no += 1
                plan = PLANS[(index + month_index + region_index) % len(PLANS)]
                city = cities[index % len(cities)]
                customer_id = f"DEMO-CUST-{customer_no}"
                rows.append(
                    _row(
                        customer_id=customer_id,
                        customer_name=f"{city}{CUSTOMER_PREFIX[index % len(CUSTOMER_PREFIX)]}增长客户 {customer_no}",
                        event_type="开通",
                        event_date=_date_in_month(month, 2 + index % 22),
                        region=region,
                        city=city,
                        plan=plan,
                        channel=CHANNELS[(index + region_index) % len(CHANNELS)],
                        industry=INDUSTRIES[(index + month_index) % len(INDUSTRIES)],
                        mrr=_plan_mrr(plan, index, month_index),
                        seat_count=3 + (index % 28),
                    )
                )

            for index in range(churn_count):
                customer_no += 1
                plan = PLANS[(index + region_index + 1) % len(PLANS)]
                city = cities[(index + 2) % len(cities)]
                customer_id = f"DEMO-CUST-{customer_no}"
                rows.append(
                    _row(
                        customer_id=customer_id,
                        customer_name=f"{city}{CUSTOMER_PREFIX[(index + 3) % len(CUSTOMER_PREFIX)]}续约关注 {customer_no}",
                        event_type="流失",
                        event_date=_date_in_month(month, 20 + index % 6),
                        region=region,
                        city=city,
                        plan=plan,
                        channel=CHANNELS[(index + month_index) % len(CHANNELS)],
                        industry=INDUSTRIES[(index + 2) % len(INDUSTRIES)],
                        mrr=_plan_mrr(plan, index, month_index),
                        seat_count=2 + (index % 18),
                        loss_reason=LOSS_REASONS[(index + month_index + region_index) % len(LOSS_REASONS)],
                    )
                )

    return rows


def _row(
    *,
    customer_id: str,
    customer_name: str,
    event_type: str,
    event_date: str,
    region: str,
    city: str,
    plan: str,
    channel: str,
    industry: str,
    mrr: float,
    seat_count: int,
    loss_reason: str = "",
) -> dict:
    service_code = "UGI"
    service_relation_key = f"{customer_id}:{service_code}"
    return {
        "tenant_id": "demo",
        "event_type": event_type,
        "customer_id": customer_id,
        "customer_name": customer_name,
        "service_relation_key": service_relation_key,
        "event_date": event_date,
        "region": region,
        "city": city,
        "service_code": service_code,
        "plan": plan,
        "channel": channel,
        "industry": industry,
        "mrr": mrr,
        "seat_count": seat_count,
        "loss_reason": loss_reason,
        "environment": "demo",
        "data_source": "mock",
        "mock_batch_id": MOCK_BATCH_ID,
        "metric_version": "v1",
        "service_owner": "Administrator",
        "notes": "用于用户增长报表和看板的确定性样本数据。",
    }


def _month_start(value: date) -> date:
    return date(value.year, value.month, 1)


def _add_months(value: date, months: int) -> date:
    year = value.year + (value.month - 1 + months) // 12
    month = (value.month - 1 + months) % 12 + 1
    return date(year, month, 1)


def _date_in_month(month: date, day: int) -> str:
    return date(month.year, month.month, min(day, 28)).isoformat()


def _plan_mrr(plan: str, row_index: int, month_index: int) -> float:
    base = {
        "基础版": 299,
        "增长版": 899,
        "商业版": 2999,
        "企业版": 8999,
    }[plan]
    return float(base + (row_index % 5) * 80 + month_index * 35)
