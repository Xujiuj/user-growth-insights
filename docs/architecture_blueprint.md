# 架构设计蓝图

## 1. 架构目标

构建一个 Frappe 自定义 App，使用户服务生命周期数据能够被统一采集、统一计算、统一展示。

架构目标：

- 一份事实数据源。
- 一套指标口径。
- 两个展示入口：Report 和 Page。
- mock 数据可演示、可识别、可清理。
- 后续可扩展到 ERPNext Customer、Subscription、Invoice。

## 2. 分层架构

```mermaid
flowchart TB
    subgraph Input["输入与初始化"]
        I1["手工录入"]
        I2["Mock Seed"]
        I3["未来外部集成"]
    end

    subgraph Fact["事实层"]
        F1["User Service Lifecycle"]
    end

    subgraph Analytics["统一分析服务层"]
        A1["Filter Contract"]
        A2["Metric Dictionary"]
        A3["Aggregation Queries"]
        A4["Snapshot Builder"]
    end

    subgraph Presentation["展示层"]
        R1["Script Report Adapter"]
        P1["Dashboard API"]
        R2["User Growth Report"]
        P2["User Growth Dashboard"]
    end

    I1 --> F1
    I2 --> F1
    I3 --> F1
    F1 --> A1 --> A2 --> A3 --> A4
    A4 --> R1 --> R2
    A4 --> P1 --> P2
```

## 3. 模块边界

| 模块 | 职责 | 不负责 |
|---|---|---|
| DocType | 录入、权限、基础校验、审计 | 报表口径计算 |
| Analytics Service | 统一筛选、指标、聚合、snapshot | UI 布局 |
| Script Report | 列、过滤器、图表、summary 适配 | 自行定义 KPI 公式 |
| Dashboard Page | 大屏布局、图表、事件流展示 | 自行计算核心指标 |
| Demo Seed | 生成可演示数据 | 生产默认注入假数据 |

## 4. 推荐服务接口

### 4.1 `normalize_filters(filters)`

输入任意 Report/Page filters，输出统一过滤契约。

输出字段：

- from_date
- to_date
- region
- city
- plan
- channel
- industry
- event_type
- service_owner
- include_mock_data

### 4.2 `get_growth_snapshot(filters)`

统一返回报表和大屏共享的数据。

```python
{
    "metrics": {
        "opening_customers": 0,
        "closing_customers": 0,
        "new_customers": 0,
        "churned_customers": 0,
        "net_growth": 0,
        "new_mrr": 0,
        "churn_mrr": 0,
        "net_mrr": 0,
        "churn_rate": 0.0,
    },
    "trend": [],
    "breakdowns": {
        "regions": [],
        "plans": [],
        "channels": [],
        "industries": [],
        "loss_reasons": [],
        "cities": [],
    },
    "latest_events": [],
    "warnings": [],
}
```

### 4.3 `get_report_rows(snapshot)`

将 snapshot 转换为 Script Report 的月度行数据。

### 4.4 `get_dashboard_payload(snapshot)`

将 snapshot 转换为大屏前端可直接渲染的结构。

## 5. 关键查询设计

### 5.1 期初存量

必须查询 `effective_date < from_date` 的历史事件：

```sql
sum(case when event_type = '开通' then 1 else -1 end)
```

MRR 期初同理：

```sql
sum(case when event_type = '开通' then mrr else -mrr end)
```

### 5.2 区间趋势

按月份和事件类型聚合：

```sql
select event_month, event_type, count(*), sum(mrr), sum(seat_count)
from tabUser Service Lifecycle
where effective_date between %(from_date)s and %(to_date)s
group by event_month, event_type
```

### 5.3 结构拆解

区域、套餐、渠道、行业、城市、流失原因均通过同一筛选条件聚合，避免不同图表口径不一致。

## 6. 权限设计

推荐角色：

| 角色 | 权限 |
|---|---|
| User Growth Admin | 全部配置、数据、mock seed 管理 |
| User Growth Operator | 新增和维护生命周期事件 |
| User Growth Analyst | 查看报表、大屏、导出数据 |
| User Growth Viewer | 只读大屏和报表 |

API 规则：

- Dashboard API 调用前检查 DocType read 权限。
- Report 继承 Frappe Report 权限。
- mock seed 命令只允许 Admin 执行。

## 7. Mock 数据策略

V1 mock 数据应覆盖：

- 至少 12 个月。
- 至少 6 个区域。
- 至少 4 个套餐。
- 至少 6 个渠道。
- 至少 6 个流失原因。
- 至少 200 条开通事件。
- 至少 40 条流失事件。
- 至少 30 条“先开通后流失”的完整生命周期路径。

mock 数据必须：

- 标记 `is_mock_data = 1`。
- 标记 `data_source = Mock`。
- 具有统一 `import_batch`。
- 支持 force rebuild。
- 支持 cleanup。

## 8. 性能设计

V1 可实时聚合。

当数据超过以下阈值时建议引入缓存或月汇总：

- 生命周期事件超过 50,000 条。
- 大屏刷新间隔小于 5 分钟。
- Report 查询超过 3 秒。
- 需要跨公司、多币种、多组织汇总。

缓存策略：

- Dashboard snapshot 可加 60-300 秒 TTL。
- Report 保持实时，除非用户选择 prepared report。
- 月汇总表用于期初、期末、趋势计算。

## 9. 实现前检查清单

- 是否确认 V1 按服务关系事件计数？
- 是否确认 `effective_date` 是唯一报表时间口径？
- 是否确认流失率公式？
- 是否确认 Report 与 Page 共享 analytics service？
- 是否确认 mock 数据不会污染生产站点？
- 是否确认 API 权限校验？
- 是否确认大屏默认时间范围和刷新策略？

