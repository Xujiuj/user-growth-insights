# 用户增长洞察 App 高性能数据库设计

> 本文档是数据库设计专项修订版。目标不是“能建表”，而是让 Frappe 自定义 App 在数据量增长后仍然具备清晰主键、低冗余、可审计、可重算、可扩展和可压测的现代数据库架构。

## 1. 设计人格与审查结论

本次设计按四个角色交叉审查：

| 人格 | 关注点 | 最终裁决 |
|---|---|---|
| 首席数据库架构师 | 主键、范式、索引、分区、冷热数据 | 高写入事实表不能依赖 Frappe `name` 作为物理主键 |
| Frappe 平台架构师 | DocType、权限、Desk、patch、队列 | 业务录入走 DocType，分析底座走独立 SQL 表 |
| 数据治理审稿人 | 幂等、血缘、mock 隔离、重算 | 所有事实必须可追溯到来源单据和指标版本 |
| 性能压测负责人 | SLA、查询模板、EXPLAIN、容量阈值 | 大屏和报表禁止实时扫事实底表 |

最终采用：

```text
Frappe 业务 DocType
  -> Outbox 事件
  -> 不可变事实表
  -> 当前状态表
  -> 日/月汇总表
  -> 大屏快照与缓存
```

这不是传统“宽表报表”，也不是把字段随意堆到 DocType 上，而是一个写侧和读侧解耦的轻量 CQRS + 事件事实模型。

## 2. 设计原则

核心原则：

- 每张表必须有明确主键，不允许无主键表。
- 主键优先使用短、稳定、递增的数值键。
- 高写入大表避免 UUIDv4、长字符串、可变业务编号作为聚簇主键。
- Frappe `name` 是框架主键，不等于高性能分析表的最佳物理主键。
- 业务单据只负责流程、权限、审计，不直接承担报表聚合。
- 事实表 append-only，不覆盖历史。
- 当前状态表可以覆盖，但必须记录来源事件。
- 汇总表和快照表是派生读模型，必须能从事实表重建。
- mock/demo 数据必须能被隔离、识别、清理。
- 每个索引必须绑定真实查询模板，禁止“看起来可能有用”的索引。
- 所有核心查询必须用 `EXPLAIN` 验收。

## 3. 官方约束与落地依据

### 3.1 Frappe 约束

- Frappe DocType 默认使用 `name` 作为主键，适合 Desk、权限、表单和普通业务记录。
- Frappe 支持通过 `frappe.db.add_index(doctype, fields, index_name)` 为 DocType 创建索引。
- Frappe 支持通过 `frappe.db.add_unique(doctype, fields, constraint_name)` 为 DocType 创建唯一约束。
- 大批量事实写入不建议逐条使用 ORM 保存完整 DocType，因为会带来权限、版本、通知、修改时间等框架写放大。

### 3.2 MariaDB / InnoDB 约束

- InnoDB 使用主键作为聚簇索引，所有二级索引都会包含主键后缀，因此主键越宽，二级索引越重。
- 主键必须唯一且非空，每张表只能有一个主键。
- `AUTO_INCREMENT` 数值主键适合高频追加写入。
- MariaDB 分区表不能包含或被外键引用。
- MariaDB 分区表的所有唯一键都必须包含分区表达式中的列。
- 分区不会让跨分区查询自动并行，也不能替代索引、汇总和缓存。

## 4. 数据库总体架构

```mermaid
flowchart TB
    subgraph Write["写侧: Frappe DocType"]
        D1["User Service Lifecycle Record"]
        D2["Mock Seed Batch"]
    end

    subgraph Event["事务事件层"]
        O["ugi_outbox_event"]
        I["ugi_idempotency_key"]
    end

    subgraph Fact["不可变事实层"]
        F["ugi_fact_service_lifecycle_event"]
        Q["ugi_dq_event_issue"]
    end

    subgraph State["当前状态层"]
        S["ugi_state_service_subscription"]
    end

    subgraph Aggregate["派生读模型"]
        A1["ugi_agg_growth_daily"]
        A2["ugi_agg_growth_monthly"]
        P["ugi_dashboard_growth_snapshot"]
        R["ugi_metric_rebuild_log"]
    end

    D1 --> O
    D2 --> O
    O --> I
    I --> F
    F --> S
    F --> A1
    A1 --> A2
    A1 --> P
    F --> Q
    R --> A1
    R --> A2
    R --> P
```

## 5. 边界与反冗余策略

### 5.1 表职责边界

| 层 | 表 | 职责 | 不负责 |
|---|---|---|---|
| 业务单据 | `tabUser Service Lifecycle Record` | 录入、审批、权限、来源审计 | 趋势聚合、大屏实时计算 |
| 事件出口 | `ugi_outbox_event` | 保证单据提交和事件投递一致 | 指标计算 |
| 幂等锁 | `ugi_idempotency_key` | 全局事件幂等 | 业务查询 |
| 事实层 | `ugi_fact_service_lifecycle_event` | 不可变生命周期事件 | 当前状态直接展示 |
| 状态层 | `ugi_state_service_subscription` | 当前订阅状态 | 历史真相 |
| 汇总层 | `ugi_agg_growth_daily/monthly` | 报表和趋势查询 | 替代事实审计 |
| 快照层 | `ugi_dashboard_growth_snapshot` | 大屏高频读取 | 长期历史存储 |

### 5.2 冗余治理

允许的受控反范式：

- 事实表保留 `tenant_id`、`business_date`、`event_type`、`customer_id`、`service_id`、`plan_id` 等查询热字段。
- 事实表保留发生时的维度 ID，用于历史归因稳定。
- 汇总表保留分子、分母和派生值，避免每次在线重算。
- 快照表保留前端 payload，换取大屏稳定低延迟。

禁止的冗余：

- 在事实表重复保存客户名称、手机号、邮箱、地址等可变文本。
- 在多个表中各自定义一套流失率、净增长、活跃数公式。
- 在 JSON 中保存需要高频过滤的核心维度。
- mock 数据与生产数据共用同一批次、同一来源标记。
- 把开通表和流失表设计成两套几乎相同的字段。

## 6. 业务 DocType 设计

### 6.1 `User Service Lifecycle Record`

这是用户服务开通/流失信息单据。使用一个 DocType 承载生命周期事件，避免开通和流失拆成两张高度重复的业务表。

Frappe 物理表：

```text
tabUser Service Lifecycle Record
```

关键字段：

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| name | VARCHAR(140) | PK | Frappe 框架主键 |
| tenant_id | VARCHAR(64) | NOT NULL | 租户或公司 |
| event_type | VARCHAR(32) | NOT NULL | activation/churn/renewal/reactivation/upgrade/downgrade |
| event_business_key | VARCHAR(128) | NOT NULL | 业务幂等键 |
| customer_code | VARCHAR(64) | NOT NULL | 客户稳定编码 |
| service_code | VARCHAR(64) | NOT NULL | 服务稳定编码 |
| plan_code | VARCHAR(64) | NOT NULL | 套餐稳定编码 |
| service_relation_key | VARCHAR(128) | NOT NULL | 客户-服务关系键 |
| effective_at | DATETIME | NOT NULL | 业务生效时间 |
| effective_date | DATE | NOT NULL | 业务生效日期 |
| channel_code | VARCHAR(64) | NULL | 渠道 |
| region_code | VARCHAR(64) | NULL | 区域 |
| churn_reason_code | VARCHAR(64) | NULL | 流失原因，仅流失事件需要 |
| mrr_delta | DECIMAL(18,2) | NOT NULL DEFAULT 0 | MRR 变化 |
| seat_delta | INT | NOT NULL DEFAULT 0 | 席位变化 |
| amount_delta | DECIMAL(18,2) | NOT NULL DEFAULT 0 | 金额变化 |
| data_source | VARCHAR(32) | NOT NULL | production/mock/import |
| environment | VARCHAR(32) | NOT NULL | production/demo/test |
| mock_batch_id | VARCHAR(64) | NULL | mock 批次 |
| submitted_event_key | VARCHAR(160) | NULL | 已投递事件键 |

DocType 约束：

| 约束 | 字段 |
|---|---|
| PK | `name` |
| UK | `tenant_id, event_business_key` |
| IDX | `tenant_id, effective_date, event_type` |
| IDX | `tenant_id, service_relation_key, effective_at` |
| IDX | `tenant_id, environment, data_source, effective_date` |

Frappe patch 示例：

```python
def execute():
    frappe.db.add_unique(
        "User Service Lifecycle Record",
        ["tenant_id", "event_business_key"],
        "uk_ugi_lifecycle_business_key",
    )
    frappe.db.add_index(
        "User Service Lifecycle Record",
        ["tenant_id", "effective_date", "event_type"],
        "idx_ugi_lifecycle_date_type",
    )
```

## 7. 物理表设计

### 7.1 `ugi_outbox_event`

事务 outbox 表，解决单据提交成功但事件投递失败的问题。

```sql
create table if not exists ugi_outbox_event (
    id bigint unsigned not null auto_increment,
    tenant_id varchar(64) not null,
    event_key varchar(160) not null,
    source_doc_type varchar(140) not null,
    source_doc_name varchar(140) not null,
    event_type varchar(64) not null,
    payload_json longtext not null,
    status varchar(32) not null default 'pending',
    retry_count int not null default 0,
    next_retry_at datetime null,
    created_at datetime not null,
    processed_at datetime null,
    error_message varchar(500) null,
    primary key (id),
    unique key uk_outbox_event_key (tenant_id, event_key),
    key idx_outbox_pending (status, next_retry_at, id),
    key idx_outbox_source (source_doc_type, source_doc_name)
) engine=InnoDB row_format=DYNAMIC;
```

设计理由：

- `id` 使用 BIGINT 递增，适合队列扫描。
- `tenant_id + event_key` 保证同租户幂等。
- `status + next_retry_at + id` 支持 worker 批量拉取 pending 事件。

### 7.2 `ugi_idempotency_key`

全局幂等锁表。它故意独立于事实分区表，用来绕开 MariaDB 分区表唯一键必须包含分区列的限制。

```sql
create table if not exists ugi_idempotency_key (
    id bigint unsigned not null auto_increment,
    tenant_id varchar(64) not null,
    event_key varchar(160) not null,
    event_type varchar(64) not null,
    business_date date not null,
    source_doc_type varchar(140) not null,
    source_doc_name varchar(140) not null,
    fact_event_id bigint unsigned null,
    created_at datetime not null,
    primary key (id),
    unique key uk_idempotency_event (tenant_id, event_key),
    key idx_idempotency_source (source_doc_type, source_doc_name)
) engine=InnoDB;
```

写入事实前先插入幂等锁。插入失败说明事件已处理或正在处理。

### 7.3 `ugi_fact_service_lifecycle_event`

不可变生命周期事实表，是所有报表和大屏的唯一事实来源。

```sql
create table if not exists ugi_fact_service_lifecycle_event (
    event_id bigint unsigned not null auto_increment,
    tenant_id varchar(64) not null,
    event_key varchar(160) not null,
    service_relation_key varchar(128) not null,
    customer_code varchar(64) not null,
    service_code varchar(64) not null,
    plan_code varchar(64) not null,
    event_type varchar(64) not null,
    event_at datetime not null,
    business_date date not null,
    received_at datetime not null,
    channel_code varchar(64) not null default 'UNKNOWN',
    region_code varchar(64) not null default 'UNKNOWN',
    churn_reason_code varchar(64) not null default 'NONE',
    mrr_delta decimal(18,2) not null default 0,
    seat_delta int not null default 0,
    amount_delta decimal(18,2) not null default 0,
    source_doc_type varchar(140) not null,
    source_doc_name varchar(140) not null,
    correction_of_event_id bigint unsigned null,
    metric_version varchar(32) not null,
    data_source varchar(32) not null,
    environment varchar(32) not null,
    mock_batch_id varchar(64) null,
    properties_json longtext null,
    created_at datetime not null,
    primary key (event_id),
    key idx_fact_date_type (tenant_id, business_date, event_type),
    key idx_fact_type_date (tenant_id, event_type, business_date),
    key idx_fact_relation_time (tenant_id, service_relation_key, event_at),
    key idx_fact_customer_time (tenant_id, customer_code, event_at),
    key idx_fact_channel_date (tenant_id, channel_code, business_date),
    key idx_fact_plan_date (tenant_id, plan_code, business_date),
    key idx_fact_region_date (tenant_id, region_code, business_date),
    key idx_fact_env_date (tenant_id, environment, data_source, business_date)
) engine=InnoDB row_format=DYNAMIC;
```

不直接在事实表上建 `unique event_key` 的原因：

- 未分区版本可以加 `unique key uk_fact_event_key (tenant_id, event_key)`。
- 一旦启用按 `business_date` 分区，MariaDB 要求所有唯一键包含分区列。
- 为了让架构从小数据平滑升级到分区大表，统一使用 `ugi_idempotency_key` 作为全局幂等锁。

索引预算：

- 事实表最多保留 8-10 个二级索引。
- 每个二级索引都以 `tenant_id` 开头，避免跨租户扫描。
- 时间范围查询必须包含 `business_date` 或 `event_at`。
- 禁止对 `properties_json` 建在线报表过滤逻辑。

### 7.4 `ugi_state_service_subscription`

当前服务订阅状态表。它是可覆盖表，用于当前状态查询和大屏活跃数补充。

```sql
create table if not exists ugi_state_service_subscription (
    id bigint unsigned not null auto_increment,
    tenant_id varchar(64) not null,
    service_relation_key varchar(128) not null,
    customer_code varchar(64) not null,
    service_code varchar(64) not null,
    current_plan_code varchar(64) not null,
    current_status varchar(32) not null,
    first_opened_at datetime null,
    latest_event_at datetime not null,
    churned_at datetime null,
    current_mrr decimal(18,2) not null default 0,
    current_seat_count int not null default 0,
    original_channel_code varchar(64) not null default 'UNKNOWN',
    current_channel_code varchar(64) not null default 'UNKNOWN',
    derived_from_event_id bigint unsigned not null,
    version int unsigned not null default 1,
    updated_at datetime not null,
    primary key (id),
    unique key uk_state_relation (tenant_id, service_relation_key),
    key idx_state_customer_status (tenant_id, customer_code, current_status),
    key idx_state_status_time (tenant_id, current_status, latest_event_at),
    key idx_state_plan_status (tenant_id, current_plan_code, current_status),
    key idx_state_channel_opened (tenant_id, original_channel_code, first_opened_at)
) engine=InnoDB;
```

并发策略：

- 使用 `tenant_id + service_relation_key` 做唯一定位。
- 更新时校验 `latest_event_at`，避免旧事件覆盖新状态。
- 晚到事件不直接覆盖当前状态，先进入补算队列。

### 7.5 `ugi_agg_growth_daily`

日报汇总表，是 Report 和 Dashboard 的主要读取来源。

```sql
create table if not exists ugi_agg_growth_daily (
    id bigint unsigned not null auto_increment,
    tenant_id varchar(64) not null,
    stat_date date not null,
    metric_version varchar(32) not null,
    service_code varchar(64) not null default 'ALL',
    plan_code varchar(64) not null default 'ALL',
    channel_code varchar(64) not null default 'ALL',
    region_code varchar(64) not null default 'ALL',
    environment varchar(32) not null,
    new_count int not null default 0,
    churn_count int not null default 0,
    reactivation_count int not null default 0,
    net_growth_count int not null default 0,
    new_mrr decimal(18,2) not null default 0,
    churn_mrr decimal(18,2) not null default 0,
    net_mrr decimal(18,2) not null default 0,
    opening_active_count int not null default 0,
    closing_active_count int not null default 0,
    churn_rate_numerator int not null default 0,
    churn_rate_denominator int not null default 0,
    rebuild_batch varchar(64) not null,
    active_flag tinyint not null default 1,
    derived_at datetime not null,
    primary key (id),
    unique key uk_agg_daily_slice (
        tenant_id, stat_date, metric_version,
        service_code, plan_code, channel_code, region_code,
        environment, rebuild_batch
    ),
    key idx_agg_daily_active_range (tenant_id, active_flag, environment, metric_version, stat_date),
    key idx_agg_daily_channel (tenant_id, stat_date, channel_code, environment),
    key idx_agg_daily_plan (tenant_id, stat_date, plan_code, environment),
    key idx_agg_daily_region (tenant_id, stat_date, region_code, environment)
) engine=InnoDB;
```

设计要点：

- 不用 NULL 表示“全部”，统一使用 `ALL`，避免唯一键中 NULL 破坏唯一性。
- 流失率保存分子和分母，不只保存百分比。
- `rebuild_batch` 支持新旧结果并存，校验后再切换 `active_flag`。

### 7.6 `ugi_agg_growth_monthly`

月汇总表。它不是简单复制日报，而是面向月报和大时间范围查询的降粒度读模型。

```sql
create table if not exists ugi_agg_growth_monthly (
    id bigint unsigned not null auto_increment,
    tenant_id varchar(64) not null,
    stat_month char(7) not null,
    metric_version varchar(32) not null,
    service_code varchar(64) not null default 'ALL',
    plan_code varchar(64) not null default 'ALL',
    channel_code varchar(64) not null default 'ALL',
    region_code varchar(64) not null default 'ALL',
    environment varchar(32) not null,
    new_count int not null default 0,
    churn_count int not null default 0,
    net_growth_count int not null default 0,
    new_mrr decimal(18,2) not null default 0,
    churn_mrr decimal(18,2) not null default 0,
    net_mrr decimal(18,2) not null default 0,
    opening_active_count int not null default 0,
    closing_active_count int not null default 0,
    rebuild_batch varchar(64) not null,
    active_flag tinyint not null default 1,
    derived_at datetime not null,
    primary key (id),
    unique key uk_agg_monthly_slice (
        tenant_id, stat_month, metric_version,
        service_code, plan_code, channel_code, region_code,
        environment, rebuild_batch
    ),
    key idx_agg_monthly_active_range (tenant_id, active_flag, environment, metric_version, stat_month)
) engine=InnoDB;
```

### 7.7 `ugi_dashboard_growth_snapshot`

大屏快照表。大屏高频请求优先读取快照，不实时 group by。

```sql
create table if not exists ugi_dashboard_growth_snapshot (
    id bigint unsigned not null auto_increment,
    tenant_id varchar(64) not null,
    snapshot_key varchar(160) not null,
    metric_version varchar(32) not null,
    filters_hash varchar(128) not null,
    payload_json longtext not null,
    generated_at datetime not null,
    expires_at datetime not null,
    source_rebuild_batch varchar(64) not null,
    status varchar(32) not null default 'active',
    primary key (id),
    unique key uk_snapshot_key (tenant_id, snapshot_key),
    key idx_snapshot_active (tenant_id, status, expires_at),
    key idx_snapshot_generated (tenant_id, generated_at)
) engine=InnoDB row_format=DYNAMIC;
```

### 7.8 `ugi_metric_rebuild_log`

指标重算日志。

```sql
create table if not exists ugi_metric_rebuild_log (
    id bigint unsigned not null auto_increment,
    tenant_id varchar(64) not null,
    rebuild_batch varchar(64) not null,
    metric_version varchar(32) not null,
    from_date date not null,
    to_date date not null,
    status varchar(32) not null,
    affected_fact_count int not null default 0,
    output_daily_count int not null default 0,
    output_monthly_count int not null default 0,
    started_at datetime not null,
    finished_at datetime null,
    error_message varchar(500) null,
    primary key (id),
    unique key uk_rebuild_batch (tenant_id, rebuild_batch),
    key idx_rebuild_status (tenant_id, status, started_at)
) engine=InnoDB;
```

### 7.9 `ugi_dq_event_issue`

数据质量问题表。

```sql
create table if not exists ugi_dq_event_issue (
    id bigint unsigned not null auto_increment,
    tenant_id varchar(64) not null,
    event_key varchar(160) null,
    source_doc_type varchar(140) null,
    source_doc_name varchar(140) null,
    issue_type varchar(64) not null,
    severity varchar(32) not null,
    payload_json longtext null,
    detected_at datetime not null,
    resolved_at datetime null,
    primary key (id),
    key idx_dq_open (tenant_id, severity, resolved_at, detected_at),
    key idx_dq_event (tenant_id, event_key)
) engine=InnoDB row_format=DYNAMIC;
```

## 8. 分区设计

### 8.1 默认策略

V1 不默认分区。只有满足以下条件才启用：

- 事实表超过 1000 万行。
- 查询总是带时间范围。
- 有按月归档或 DROP PARTITION 的需求。
- DBA 能维护未来分区。

### 8.2 分区版本事实表

启用分区后，事实表主键必须包含 `business_date`，所有唯一键也必须包含 `business_date`。全局幂等仍由 `ugi_idempotency_key` 承担。

```sql
alter table ugi_fact_service_lifecycle_event
partition by range columns (business_date) (
    partition p202601 values less than ('2026-02-01'),
    partition p202602 values less than ('2026-03-01'),
    partition pmax values less than (maxvalue)
);
```

分区验收：

- 查询必须包含 `business_date between ... and ...`。
- `EXPLAIN PARTITIONS` 必须显示分区裁剪。
- 分区表不加数据库外键。
- 提前创建未来 3-6 个月分区。
- 历史清理优先 `DROP PARTITION`。

## 9. 查询模板与索引绑定

| 场景 | SQL 入口 | 命中索引 | SLA |
|---|---|---|---|
| 单服务关系当前状态 | `ugi_state_service_subscription` | `uk_state_relation` | P95 < 50ms |
| 客户事件时间线 | `ugi_fact_service_lifecycle_event` | `idx_fact_customer_time` | P95 < 200ms |
| 日趋势报表 | `ugi_agg_growth_daily` | `idx_agg_daily_active_range` | P95 < 500ms |
| 月趋势报表 | `ugi_agg_growth_monthly` | `idx_agg_monthly_active_range` | P95 < 500ms |
| 渠道排行 | `ugi_agg_growth_daily` | `idx_agg_daily_channel` | P95 < 500ms |
| 套餐排行 | `ugi_agg_growth_daily` | `idx_agg_daily_plan` | P95 < 500ms |
| 大屏首页 | `ugi_dashboard_growth_snapshot` | `uk_snapshot_key` | P95 < 300ms |

日报趋势查询模板：

```sql
select
    stat_date,
    sum(new_count) as new_count,
    sum(churn_count) as churn_count,
    sum(net_growth_count) as net_growth_count,
    sum(new_mrr) as new_mrr,
    sum(churn_mrr) as churn_mrr,
    sum(net_mrr) as net_mrr
from ugi_agg_growth_daily
where tenant_id = %(tenant_id)s
  and active_flag = 1
  and environment = %(environment)s
  and metric_version = %(metric_version)s
  and stat_date between %(from_date)s and %(to_date)s
  and service_code = %(service_code)s
  and plan_code = %(plan_code)s
group by stat_date
order by stat_date;
```

禁止在线查询：

- 无时间范围扫描事实表。
- 大屏直接对事实表 `group by`。
- 在线请求对事实表做 `count(distinct customer_code)`。
- 在线请求用 `OFFSET 100000` 深分页。
- 在线请求按 JSON 字段过滤。
- 查询条件缺少 `tenant_id`。

## 10. 写入链路

```mermaid
sequenceDiagram
    participant U as User
    participant D as DocType
    participant O as Outbox
    participant W as Worker
    participant I as Idempotency
    participant F as Fact
    participant S as State
    participant A as Aggregates

    U->>D: submit lifecycle record
    D->>O: insert outbox in same transaction
    W->>O: fetch pending event
    W->>I: insert idempotency key
    I-->>W: success or duplicate
    W->>F: append fact event
    W->>S: upsert current subscription state
    W->>A: mark date window dirty
    W->>O: mark processed
```

关键规则：

- DocType 提交和 Outbox 插入必须在同一事务内。
- Worker 先写幂等锁，再写事实表。
- 事实写入成功后更新 `fact_event_id` 到幂等锁表。
- 状态表更新必须比较事件时间，防止旧事件覆盖新状态。
- 汇总重算异步执行，不能阻塞单据提交。

## 11. 汇总、补算与重算

### 11.1 增量汇总

日常增量：

1. Worker 写入事实。
2. 将 `business_date` 加入 dirty window。
3. 汇总任务按日期窗口重算。
4. 新汇总写入新 `rebuild_batch`。
5. 对账通过后切换 `active_flag`。
6. 相关 dashboard snapshot 标记 stale。

### 11.2 晚到事件

晚到事件处理：

- 事实照常写入。
- 标记受影响日期。
- 重算该日期到当前日期的相关状态和汇总。
- 生成重算日志。
- 刷新对应快照。

### 11.3 指标版本

所有汇总和快照必须带 `metric_version`。

典型版本：

| 版本 | 说明 |
|---|---|
| v1 | 以事件生效日计算新增和流失 |
| v2 | 流失增加宽限期规则 |
| v3 | 回流单独计数，不抵消新增 |

指标口径变化时不修改旧结果，使用新 `metric_version` 重算。

## 12. Mock / Demo 隔离

mock 数据必须满足：

- `environment = demo` 或 `test`。
- `data_source = mock`。
- `mock_batch_id` 非空。
- 生产查询默认 `environment = production`。
- 大屏 demo 模式必须显式启用。
- mock 不能使用真实手机号、邮箱、合同号、客户名称。

污染检测：

```sql
select count(*) as polluted_rows
from ugi_fact_service_lifecycle_event
where environment = 'production'
  and data_source = 'mock';
```

一旦结果大于 0，验收失败。

## 13. 可观测与运维指标

| 维度 | 指标 |
|---|---|
| Outbox | pending 数、失败数、最大延迟、重试次数 |
| 幂等 | 重复事件数、冲突来源、未绑定 fact 的锁 |
| 事实层 | 每日事件数、晚到事件数、修正事件数 |
| 状态层 | upsert 耗时、旧事件拒绝数 |
| 汇总层 | 重算耗时、输出行数、差异行数 |
| 快照层 | 命中率、过期快照数、生成耗时 |
| 查询 | P95/P99、慢查询、filesort、临时表 |
| 数据质量 | error/warning 数、未解决数量 |

对账规则：

```text
已提交 lifecycle DocType 数 = outbox 已生成事件数
outbox processed 数 = fact 写入事件数
当前 active 数 = 历史开通 + 回流 - 流失 - 到期
日报新增数 = 当日 activation 事实聚合结果
日报流失数 = 当日 churn 事实聚合结果
```

## 14. 性能验收标准

### 14.1 SLA

| 操作 | 验收标准 |
|---|---|
| DocType 提交 | P95 < 200ms，不包含异步汇总 |
| Outbox 拉取 100 条 | P95 < 100ms |
| 事实写入 | P95 < 50ms |
| 单服务关系状态查询 | P95 < 50ms |
| 客户事件时间线 | P95 < 200ms |
| 30 天报表趋势 | P95 < 500ms |
| 12 个月报表趋势 | P95 < 800ms |
| 大屏快照读取 | P95 < 300ms |

### 14.2 EXPLAIN 验收

核心查询必须满足：

- `type` 不得为 `ALL`，除非扫描的是小型维表。
- `key` 必须命中设计索引。
- `rows` 估算必须与过滤后数据量同量级。
- 大屏查询不得出现大范围 `Using temporary; Using filesort`。
- 分区表查询必须验证分区裁剪。

### 14.3 一票否决

出现以下任一情况，数据库设计不通过：

- 大表无主键。
- 高写入事实表使用宽字符串作为聚簇主键。
- 报表和大屏直接扫业务 DocType。
- 开通和流失拆成两张重复业务表且无统一事实源。
- 生产查询无法排除 mock 数据。
- 指标没有 `metric_version`。
- 汇总表不能回溯重算。
- 分区表设计忽略唯一键必须包含分区列的限制。
- 在线查询缺少 `tenant_id` 或时间范围。
- 核心查询没有 EXPLAIN 证据。

## 15. Frappe 实施计划

### 15.1 Patch 顺序

1. 创建业务 DocType。
2. 为业务 DocType 添加唯一约束和索引。
3. 创建 `ugi_outbox_event`。
4. 创建 `ugi_idempotency_key`。
5. 创建事实表、状态表、汇总表、快照表。
6. 创建 outbox worker。
7. 创建汇总重算任务。
8. 创建 mock seed 和 cleanup。
9. 创建 Report 和 Page API，只读取汇总或快照。

### 15.2 代码边界

| 模块 | 数据访问规则 |
|---|---|
| DocType controller | 只写 DocType 和 Outbox |
| outbox worker | 写幂等锁、事实表、状态表 |
| aggregation service | 读事实表，写汇总表 |
| report service | 读汇总表 |
| dashboard service | 优先读快照，必要时读汇总表 |
| mock service | 写 demo/test 数据，支持清理 |

## 16. ADR

```markdown
# ADR-001: 使用事件事实表和派生读模型支撑用户增长分析

## 状态
提议通过

## 背景
用户增长 App 同时需要业务单据、报表和大屏。如果报表直接查询 Frappe DocType，会导致查询口径分散、索引难以控制、大屏刷新不稳定、mock 数据污染风险增大。

## 决策
业务录入使用 Frappe DocType。提交后写入 Outbox，由异步 worker 生成不可变事实事件。报表和大屏读取日/月汇总表及 dashboard snapshot，不直接扫描业务 DocType 或事实底表。

## 备选方案
1. 直接基于 DocType 做报表：实现快，但性能和口径长期不可控。
2. 单张宽表承载所有字段：查询简单，但冗余失控，历史归因和重算困难。
3. 事件事实 + 状态表 + 汇总表 + 快照：复杂度适中，可审计、可重算、可扩展。

## 后果
读性能更稳定，指标口径可治理；代价是需要维护 outbox、worker、重算任务和数据质量监控。
```

## 17. 参考依据

- Frappe Database API：用于确认 `frappe.db.add_index` 和 `frappe.db.add_unique` 的 patch 落地方式。
  <https://docs.frappe.io/framework/user/en/api/database>
- MariaDB Primary Key Constraints：用于确认主键唯一非空、单表唯一主键、InnoDB 聚簇索引等约束。
  <https://mariadb.com/docs/server/architecture/server-constraints/primary-key-constraints>
- MariaDB InnoDB Indexes：用于确认 InnoDB 二级索引包含主键后缀，因此高写入大表应控制主键宽度。
  <https://mariadb.com/docs/storage-engines/innodb/schema-design/indexes/primary-keys/>
- MariaDB Partitioning Limitations：用于确认分区表外键限制、唯一键必须包含分区表达式列、跨分区查询不会自动并行等限制。
  <https://mariadb.com/docs/server/server-usage/partitioning-tables/partitioning-limitations>
- MariaDB Foreign Keys：用于确认分区表不能包含外键或被外键引用，外键列必须满足索引与类型要求。
  <https://mariadb.com/docs/server/ha-and-performance/optimization-and-tuning/optimization-and-indexes/foreign-keys>
