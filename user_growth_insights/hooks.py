app_name = "user_growth_insights"
app_title = "用户增长洞察"
app_publisher = "Codex"
app_description = "客户服务生命周期记录、增长分析报表与投屏看板。"
app_email = "codex@example.com"
app_license = "MIT"

after_install = "user_growth_insights.install.after_install"

app_include_js = []
app_include_css = []

page_js = {
    "user-growth-dashboard": "user_growth_insights/user_growth_insights/page/user_growth_dashboard/user_growth_dashboard.js",
}

page_css = {
    "user-growth-dashboard": "user_growth_insights/user_growth_insights/page/user_growth_dashboard/user_growth_dashboard.css",
}

fixtures = [
    {
        "dt": "Custom Field",
        "filters": [["module", "=", "User Growth Insights"]],
    }
]
