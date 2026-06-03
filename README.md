# User Growth Insights

一个 Frappe 自定义应用，用一张“客户服务生命周期”事实单据，把开通、流失、续约、升级、降级这些变化记下来，再在报表和看板里统一展示增长情况。

这个项目不是 CRM，也不是完整 BI。它更像一个轻量的增长运营样例：数据能录、口径能算、管理层能看趋势，运营同学也能回到明细里查原因。

## 做了什么

需求文档里的三个核心功能都已经落地：

- 客户服务生命周期单据：记录一次客户服务关系的变化。
- 用户增长月度报表：按月看新增、流失、净增长、MRR 和流失率。
- 用户增长数据大屏：把 KPI、趋势、风险、区域、套餐、渠道、流失原因放在一个页面里。

另外加了一个公开投屏页 `/growth-dashboard`。它只返回 demo 聚合数据，适合会议室投屏，不要求登录。

## 页面截图

### 1. 客户服务生命周期单据

![客户服务生命周期列表](output/playwright/lifecycle-list.png)

这张表记录的是“什么时候、哪个客户、哪条服务关系发生了什么变化”。后面的报表和看板都从这里取数，避免每个页面自己算一套。

### 2. 用户增长月度报表

![用户增长月度报表](output/playwright/monthly-report.png)

报表保留了 Frappe 的筛选和表格体验：可以按时间、环境、区域、套餐、渠道筛。上方先给汇总数字，下方再看月度走势和明细行。

### 3. Desk 增长看板

![Desk 增长看板](output/playwright/desk-dashboard.png)

Desk 看板面向日常运营。第一屏先看当前规模和增长趋势，右侧放关注事项，下面再拆城市、区域、套餐、渠道和流失原因。

### 4. 公开投屏页

![公开投屏页](output/playwright/public-screen.png)

投屏页和 Desk 看板用同一套指标接口，但布局更适合横屏。它不展示客户明细，只展示 demo 聚合结果。

## 页面入口

- 生命周期单据：Desk 搜索 `User Service Lifecycle`
- 月度报表：Desk 搜索 `User Growth Report`
- Desk 看板：`/app/user-growth-dashboard`
- 公开投屏：`/growth-dashboard`

## 主要结构

```text
user_growth_insights/
  user_growth_insights/
    analytics.py                         # 报表和看板共用的指标计算
    mock_data.py                         # 13 个月 demo 数据
    hooks.py                             # Frappe app hooks
    www/growth-dashboard.html            # 公开投屏页
    user_growth_insights/
      doctype/user_service_lifecycle/    # 生命周期单据
      report/user_growth_report/         # 月度报表
      page/user_growth_dashboard/        # Desk 看板
  docs/                                  # 需求、设计、口径、数据库设计
  output/playwright/                     # README 截图
```

## 指标口径

当前版本按“客户-服务关系”统计，不按自然人账号或企业 Logo 去重。

- 新增服务：开通、重新开通等正向生命周期事件数量。
- 流失服务：流失、降级等负向生命周期事件数量。
- 净增长：新增服务 - 流失服务。
- 新增 MRR：正向事件带来的 MRR。
- 流失 MRR：负向事件减少的 MRR。
- 净 MRR：新增 MRR - 流失 MRR。
- 流失率：区间流失服务 / 期初存量估算。

这些计算集中在 `user_growth_insights.analytics`，报表和看板共用同一份结果。

## 安装

在 Frappe bench 中安装：

```bash
bench get-app /path/to/user_growth_insights
bench --site your-site install-app user_growth_insights
bench --site your-site migrate
bench --site your-site clear-cache
```

重建 demo 数据：

```bash
bench --site your-site execute user_growth_insights.mock_data.seed_mock_lifecycle_data
bench --site your-site clear-cache
```

本地这个项目的启动脚本在仓库根目录外层也有准备：

```bash
../scripts/start-user-growth-insights.sh
```

## 权限

默认按 Frappe 角色控制：

- `System Manager`：完整管理。
- `Sales Manager`：可维护生命周期事件，可看报表和看板。
- `Sales User`：偏只读查看。

公开投屏页只返回 demo 聚合数据，不返回客户级明细。

## 本地验证

```bash
python -m compileall user_growth_insights/user_growth_insights
node --check user_growth_insights/user_growth_insights/page/user_growth_dashboard/user_growth_dashboard.js
node --check user_growth_insights/user_growth_insights/report/user_growth_report/user_growth_report.js
```

截图用 Playwright 在本地 Frappe 站点上采集，当前图片对应：

- `http://127.0.0.1:8000/app/user-service-lifecycle`
- `http://127.0.0.1:8000/app/query-report/User%20Growth%20Report`
- `http://127.0.0.1:8000/app/user-growth-dashboard`
- `http://127.0.0.1:8000/growth-dashboard`

## 后续可以补的东西

- 把当前实时聚合替换成月度汇总表或 dashboard snapshot。
- 给公开投屏页加一个生产环境禁用开关的部署说明。
- 给报表增加 cohort、行业分层和渠道 ROI。
- 给大屏加只读 token 或 IP allowlist，避免以后 demo 页被误用于生产数据。
