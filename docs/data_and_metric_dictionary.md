# 数据模型与指标字典

## 1. 业务对象字典

| 对象 | 定义 | V1 处理方式 |
|---|---|---|
| 客户 | 业务主体，可以是企业、机构或账号主体 | 通过客户编号、客户名称记录 |
| 服务关系 | 客户开通某个套餐/服务形成的可计量关系 | 用服务关系编号表示 |
| 生命周期事件 | 服务关系发生开通或流失时记录的一条事实 | `User Service Lifecycle` 中的一行 |
| mock 数据 | 用于演示和验收的模拟生命周期事件 | 必须标记、可清理、可重建 |

V1 默认按服务关系统计增长，不按自然人账号、不按联系人、不按企业 logo 去重。

## 2. DocType 字段字典

DocType：`User Service Lifecycle`

| 字段 | 类型 | 必填 | 说明 | 规则 |
|---|---|---:|---|---|
| customer_id | Data | 是 | 客户编号 | 可来自外部系统或 mock 生成 |
| customer_name | Data | 是 | 客户名称 | 用于列表、报表和事件流展示 |
| service_relation_id | Data | 是 | 服务关系编号 | 同一服务关系的开通/流失应使用同一编号 |
| event_type | Select | 是 | 事件类型 | V1 仅支持开通、流失 |
| event_date | Date | 是 | 录入或业务事件日期 | 用于审计和排序 |
| effective_date | Date | 是 | 指标生效日期 | 报表按该日期入账 |
| region | Select/Link | 是 | 区域 | V1 可 Select，生产建议主数据化 |
| city | Data/Link | 是 | 城市 | 应与区域匹配 |
| plan | Select/Link | 是 | 套餐 | V1 支持 Starter/Growth/Business/Enterprise |
| channel | Select/Link | 是 | 获客渠道 | 用于渠道贡献分析 |
| industry | Select/Link | 是 | 行业 | 用于行业结构分析 |
| mrr | Currency | 是 | 月经常性收入 | 开通为新增 MRR，流失为损失 MRR |
| seat_count | Int | 是 | 席位数 | 可作为辅助规模指标 |
| loss_reason | Select/Link | 条件必填 | 流失原因 | 仅流失事件必填 |
| service_owner | Link User | 否 | 负责人 | 用于归属和后续权限扩展 |
| is_mock_data | Check | 是 | 是否 mock 数据 | 演示数据必须为 1 |
| data_source | Select | 是 | 数据来源 | Manual、Mock、Import、Integration |
| import_batch | Data | 否 | 导入批次 | 便于批量回滚和审计 |
| notes | Small Text | 否 | 备注 | 不参与核心统计 |

## 3. 数据规则

- `event_type = 流失` 时，`loss_reason` 必填。
- `event_type = 开通` 时，`loss_reason` 应为空。
- `mrr >= 0`。
- `seat_count >= 0`。
- `effective_date` 是所有报表和大屏的统一时间口径。
- 流失事件应能找到同 `service_relation_id` 的历史开通事件。
- 默认不允许未来生效日期，管理员可通过配置例外。
- mock 数据必须能通过 `is_mock_data` 或 `import_batch` 批量识别。

## 4. 指标字典

| 指标 | 公式 | 时间口径 | 备注 |
|---|---|---|---|
| 新增服务关系数 | `count(event_type = 开通)` | effective_date | 默认简称“新增客户”时需注明服务关系口径 |
| 流失服务关系数 | `count(event_type = 流失)` | effective_date | 默认简称“流失客户”时需注明服务关系口径 |
| 净增长 | `新增服务关系数 - 流失服务关系数` | effective_date | 正数代表扩张 |
| 新增 MRR | `sum(mrr where event_type = 开通)` | effective_date | 收入增长输入 |
| 流失 MRR | `sum(mrr where event_type = 流失)` | effective_date | 收入损耗 |
| 净 MRR | `新增 MRR - 流失 MRR` | effective_date | 收入净变化 |
| 新增席位 | `sum(seat_count where event_type = 开通)` | effective_date | 辅助规模指标 |
| 流失席位 | `sum(seat_count where event_type = 流失)` | effective_date | 辅助风险指标 |
| 期初存量估算 | `筛选开始日前累计开通 - 累计流失` | effective_date < from_date | 必须基于历史事件，不得从 0 开始 |
| 期末存量估算 | `期初存量估算 + 区间净增长` | selected range | 页面文案必须标注估算 |
| 客户流失率 | `区间流失服务关系数 / max(期初存量估算, 1)` | selected range | 报表和大屏统一公式 |
| 收入流失率 | `区间流失 MRR / max(期初 MRR 估算, 1)` | selected range | P1 指标 |
| 流失原因集中度 | `Top 3 流失原因数量 / 全部流失数量` | selected range | 用于风险提示 |

## 5. 统一筛选契约

Report 和 Dashboard 使用同一套筛选字段：

| 筛选字段 | 说明 |
|---|---|
| from_date | 生效日期开始 |
| to_date | 生效日期结束 |
| region | 区域 |
| city | 城市 |
| plan | 套餐 |
| channel | 获客渠道 |
| industry | 行业 |
| event_type | 开通/流失 |
| service_owner | 负责人 |
| include_mock_data | 是否包含 mock 数据 |

## 6. 跨页面一致性要求

在相同筛选条件下：

- Report 的 summary 与 Dashboard 的 KPI 必须一致。
- Report 的月度趋势与 Dashboard 主趋势图必须一致。
- 流失率必须使用同一公式。
- 期初/期末估算必须来自同一分析服务。
- 若某指标是估算，两个页面都必须标注。

