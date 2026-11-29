# 主张清单与证据口径

## 清单字段

使用 `templates/claim-ledger.json`，替换空字段并新增主张。模板是骨架，不是有效核查结果。

- `article`：保存 `url`、`title`、`published_at`、`checked_at`、`full_text`；未知日期填“未注明”，不得猜测。
- `claims[]`：每项保存唯一 `id`、`quote`（原文逐字）、`location`、`context`（相邻限定词）、`proposition`（忠实释义）、`kind`（numeric/mechanism/causal/forecast/rhetoric）。
- `scope`：分别写 `subject`、`time`、`geography`、`unit`、`statistic`、`conditions`。未知写“来源未说明”，不擅自补齐。
- `evidence[]`：保存唯一 `id`、`url`、`title`、`publisher`、`published_at`、`accessed_at`、`quote`、`tier`和`role`。
- `tier`：primary_corporate / regulator / original_research / professional_media / other。
- `role`：direct_origin / independent_measurement / independent_rules / reprint / model_estimate / other。
- `assessment`：保存 `verdict`、`reason`、`evidence_ids`、`comparison_note`、`correction`、`uncertainties`。支持或附条件支持时允许correction为空，不为满足字段虚构错误。
- `verdict`：supported / supported_with_conditions / misleading / contradicted / unverified。
- `contradicted`：另写非空 `contradiction_detail`，指出哪段反证、比较是否同口径；缺证不够。

源摘录必须是实际读取的文字。URL字段保存工具返回且读取过的最终公开网址；禁止自行推断网址slug。无法取得正文的来源不能冒充已读取证据，放入未决项。

## 核验十项口径

一、**日期**：事件日、公告日、转载日、年份、时区、报告更新版是否区分？查到早期类似事件是否真能证明当次报道错误？
二、**单位**：功率MW与电量MWh、比例与百分点、美元与人民币、名义与实际值是否混用？
三、**统计量**：峰值、平均值、额定能力、注册容量、可用容量和实际交付是否可比较？
四、**时长**：调度窗口不等于全程恒定峰值；缺曲线不能用峰值乘时长冒称实际电量。
五、**集合**：设备数不等于客户数；制造商、拥有者、运营商、地区和项目可能交叉，不能无条件相加或相减。
六、**价格点位**：日前与实时、节点与交易枢纽、逐小时与全天平均不等价。价格触发阈值不等于物理故障阈值。
七、**条件**：原文是否保留“如果、最高、预计、约、可能”？不能先删除条件再批评。理论能力不等于实测。
八、**预测期限**：by/in、累计/每年、预测区间上限/基准值、系统节省/客户补偿/企业收入分开。
九、**因果**：发生调度不证明独力避免停电；有潜在价值不证明普遍替代基建；占比小也不证明边际无价值。
十、**证据独立性**：企业公告证明“企业这样披露”；转述不算新计量；受委托研究应披露资助，不因此直接判假。

## 失败与范围

- 正文不可读取：停在原文获取，不写全文核查结论。
- 外部模型故障：服从当前故障闸，记录状态，不自动重试、降级、换厂、驱动下游。
- 子任务结构提交失败：保留成功结果；如许可且文件已存在，读取现成笔记。区分研究失败、提交失败和路径写入失败，不自动重跑。
- 路径/权限失败：只报告实际失败，不假定所有设备或工具均不可用。选共享获授权路径并遵循工具审批；不借路径绕权限。
- 原报告PDF未完整读取：只能引用已读取发布页能支持的结论；模型假设和表格未核实须说明。
- 官方历史表缺行：不能把“未读到紧急告警”写成“官方确认没有告警”。
- 部分覆盖：列出未覆盖配图、截图、气温、造价或次要类比，不能称每项均已证实。
