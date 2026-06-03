from __future__ import annotations

import frappe


VALUE_MAP = {
    "event_type": {
        "Activation": "开通",
        "Churn": "流失",
        "Reactivation": "重新开通",
        "Renewal": "续约",
        "Upgrade": "升级",
        "Downgrade": "降级",
    },
    "region": {
        "East China": "华东",
        "North China": "华北",
        "South China": "华南",
        "Southwest": "西南",
        "Central China": "华中",
        "Northwest": "西北",
    },
    "city": {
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
    },
    "plan": {
        "Starter": "基础版",
        "Growth": "增长版",
        "Business": "商业版",
        "Enterprise": "企业版",
    },
    "channel": {
        "Website": "官网线索",
        "Sales Sourced": "销售拓展",
        "Partner": "渠道伙伴",
        "Event": "市场活动",
        "Content": "内容转化",
        "Referral": "客户转介绍",
    },
    "industry": {
        "Education": "教育",
        "Manufacturing": "制造",
        "Retail": "零售",
        "Finance": "金融",
        "Healthcare": "医疗健康",
        "Enterprise Services": "企业服务",
        "Government": "政府与公共事业",
    },
    "loss_reason": {
        "Price Sensitivity": "价格敏感",
        "Need Changed": "需求变化",
        "Competitor Migration": "迁移竞品",
        "Service Experience": "服务体验",
        "Project Ended": "项目结束",
        "Budget Frozen": "预算冻结",
    },
}


def execute():
    if not frappe.db.table_exists("User Service Lifecycle"):
        return

    for fieldname, values in VALUE_MAP.items():
        for source, target in values.items():
            frappe.db.sql(
                f"""
                update `tabUser Service Lifecycle`
                set `{fieldname}` = %s
                where `{fieldname}` = %s
                """,
                (target, source),
            )

    _localize_customer_names()
    frappe.db.commit()


def _localize_customer_names():
    rows = frappe.db.sql(
        """
        select name, customer_id, city, event_type
        from `tabUser Service Lifecycle`
        where data_source = 'mock'
        """,
        as_dict=True,
    )
    for row in rows:
        tail = str(row.customer_id or row.name)[-4:]
        customer_name = f"{row.city}续约关注客户 {tail}" if row.event_type == "流失" else f"{row.city}增长客户 {tail}"
        frappe.db.set_value("User Service Lifecycle", row.name, "customer_name", customer_name, update_modified=False)
