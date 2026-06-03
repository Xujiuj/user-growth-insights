# 用户增长 App 设计文档

## 目标

交付一个可安装的 Frappe 自定义 App，以“服务开通/流失事件”为分析原点，形成数据录入、经营报表和大屏展示的闭环。

## 需求拆解

### 1. 用户服务开通/流失信息单据

必须支持记录：

- 哪个客户发生了服务事件。
- 事件是开通还是流失。
- 事件发生时间。
- 事件关联的区域、城市、套餐、渠道、行业。
- 对收入影响的 MRR 与席位数。
- 流失时的原因归类。

预设 mock 数据要足够支撑报表和大屏，不应只有几条示例。因此 mock 数据覆盖 13 个月、6 大区域、30 个城市、4 个套餐、6 个渠道和 7 个行业。

### 2. 用户增长数据报表

报表要回答管理者最常问的经营问题：

- 过去一段时间增长多少客户？
- 流失多少客户？
- 净增长是否为正？
- 新增和流失对 MRR 的影响如何？
- 流失率有没有抬头？

报表按月聚合，并提供日期、区域、套餐过滤。

### 3. 用户增长数据大屏

大屏面向经营会议、运营战情室或销售周会。它不只是表格，而是把关键指标压缩到第一屏：

- 当前客户估算。
- 净增长。
- 净 MRR。
- 流失率。
- 趋势图。
- 区域、渠道、套餐、城市和流失原因结构。
- 最新事件流。

## 技术结构

```text
user_growth_insights/
  user_growth_insights/
    hooks.py
    install.py
    mock_data.py
    patches.txt
    doctype/
      user_service_lifecycle/
    report/
      user_growth_report/
    page/
      user_growth_dashboard/
```

## 数据流

```mermaid
sequenceDiagram
    participant Installer as after_install / patch
    participant DocType as User Service Lifecycle
    participant Report as User Growth Report
    participant PageAPI as Dashboard API
    participant Page as Desk Page

    Installer->>DocType: 写入 mock 开通/流失事件
    Report->>DocType: SQL 查询日期/区域/套餐范围
    Report-->>Report: 月度聚合增长、流失、MRR、流失率
    Page->>PageAPI: frappe.call 获取大屏数据
    PageAPI->>DocType: 查询事实事件
    PageAPI-->>Page: 返回趋势、区域、渠道、榜单、事件流
```

## 关键设计决策

- 使用事件事实表，而不是客户主数据表。原因是增长分析关注变化过程，事件表更容易按时间聚合和回放。
- 将 mock 数据写在 Python seeder 中，而不是静态 CSV。原因是可按安装当天生成合理日期范围，也便于 force 重建。
- 报表使用 Script Report。原因是需要返回图表和汇总卡，且聚合逻辑比 Query Report 更适合放在 Python 中。
- 大屏使用 Desk Page。原因是 Frappe 原生页面更适合在后台权限、用户角色和 Desk 导航中使用。
- 前端依赖 Frappe 自带的 `frappe.Chart`，不新增外部依赖。

## 后续可扩展方向

- 将“开通/流失”升级为更完整的生命周期事件，例如续费、扩容、降配、召回。
- 与 Customer、Subscription、Sales Invoice 等 ERPNext 对象建立 Link。
- 增加 cohort 留存分析、渠道 ROI、行业分层等更深的增长模型。
- 将区域展示接入地图组件或 ECharts 地图。

