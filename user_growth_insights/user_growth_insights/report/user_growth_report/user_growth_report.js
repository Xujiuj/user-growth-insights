frappe.query_reports["User Growth Report"] = {
    onload(report) {
        report.page.set_title(__("用户增长月度报表"));
        report.page.add_inner_button(__("返回看板"), () => {
            frappe.set_route("user-growth-dashboard");
        });
        report.page.add_inner_button(__("服务明细"), () => {
            frappe.set_route("List", "User Service Lifecycle");
        });
    },
    filters: [
        {
            fieldname: "from_date",
            label: __("开始日期"),
            fieldtype: "Date",
            default: frappe.datetime.add_months(frappe.datetime.month_start(), -12),
            reqd: 1,
        },
        {
            fieldname: "to_date",
            label: __("结束日期"),
            fieldtype: "Date",
            default: frappe.datetime.month_end(),
            reqd: 1,
        },
        {
            fieldname: "environment",
            label: __("环境"),
            fieldtype: "Select",
            options: [
                { label: __("经营样本"), value: "demo" },
                { label: __("生产数据"), value: "production" },
                { label: __("测试数据"), value: "test" },
            ],
            default: "demo",
            reqd: 1,
        },
        {
            fieldname: "metric_version",
            label: __("指标版本"),
            fieldtype: "Data",
            default: "v1",
            reqd: 1,
        },
        {
            fieldname: "region",
            label: __("区域"),
            fieldtype: "Select",
            options: "\n华东\n华北\n华南\n西南\n华中\n西北",
        },
        {
            fieldname: "plan",
            label: __("套餐"),
            fieldtype: "Select",
            options: "\n基础版\n增长版\n商业版\n企业版",
        },
        {
            fieldname: "channel",
            label: __("渠道"),
            fieldtype: "Select",
            options: "\n官网线索\n销售拓展\n渠道伙伴\n市场活动\n内容转化\n客户转介绍",
        },
    ],
};
