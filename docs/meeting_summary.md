# 组会汇报：从合成政策规则到 DeepSeek 偏好学习

更新日期：2026 年 12 月 17 日。Task 2 的划分与历史已统一采用正式 Task 3 材料。

## 研究问题

LLM 能否根据政策制定者过去的利率决策，识别其通胀与就业偏好？当文字标签与实际行为冲突时，模型更依赖哪一类信息？项目已完成合成情景实验和美国历史宏观情景稳健性检验。

## Task 1：构建宏观情景

历史面板包含 104 个季度，103 个完整失业／产出观测用于 Okun 校准：产出缺口 = 0.156371 − 0.946960 × 失业缺口。由 320 个候选组合筛出 144 个，再从 16 个通胀／失业格子各抽取六个，形成 96 个基础情景，另加中性控制 S000。

![情景覆盖](../results/task1/coverage.png)

通胀、失业率和预期通胀缺口的单位是百分点（pp）；产出缺口是相对潜在 GDP 的百分比（%）。

## Task 2：固定政策规则和正式实验材料

| 类型 | 通胀系数 | 失业系数 | 真实偏好比 |
| --- | --- | --- | --- |
| A | 25 | 5 | 5 |
| B | 20 | 10 | 2 |
| C | 15 | 15 | 1 |
| D | 10 | 20 | 0.5 |
| E | 5 | 25 | 0.2 |

所有类型的截距为零、预期系数为 8、产出系数为 2。利率决策以 5 bps 为步长，中点远离零取整，并截断至 −100 至 100 bps。

划分直接采用 Task 3 冻结测试表：48 个训练情景、48 个主测试情景，S000 单独评价。每类有十组完整历史，每组 20 条；Task 3 使用各组的 2、5、10、20 条嵌套前缀。全部五类合计 50 组完整历史、1,000 条保存的决策。训练与测试无交叉。

材料入口：[划分表](../results/task2/scenario_split.csv)、[决策历史](../results/task2/decision_histories.csv)、[当前 Task 2 Word](task2_progress_note.docx)。

## Task 3：已完成的模型实验

四条件为 label_only、decisions_only、aligned、conflict。共 645 个上下文，Type C 的两个冲突方向分别保留；A/C/E 为主分析，B/D 为补充分析。

- 合成情景：645 × 49 = 31,605 个有效答案；保存的 31,625 条记录包含 20 次失败尝试。
- 历史情景：保留相同合成决策历史，以 75 个美国季度作为测试输入，共 48,375 个有效答案。
- 历史情景的评价真值仍由五种合成规则计算，不是真实美联储决策。

原报告显示，更多历史通常改善预测，一致标签的帮助因类型而异，冲突标签在较长历史下仍有影响。预测更准确与偏好系数恢复更准确是两个不同指标，不能互相替代。

完整数值和结论见 [合成实验报告](task3/synthetic_experiment.docx)、[历史实验报告](task3/historical_robustness.docx)及 [最终工作簿](../results/task3/historical/robustness_results.xlsx)。

## 复现与验证

`python scripts/run_pipeline.py` 运行 Task 1，并从正式 Task 3 输入导出 Task 2。它不再搜索新划分或抽取另一组历史。

`python scripts/task3/verify_artifacts.py` 检查正式材料。`python scripts/task3/task3.py --responses data/task3/historical/responses.csv` 离线复现历史实验分析。`results/` 保存正式结果，`outputs/` 只在本地复现时产生临时文件，并被 Git 忽略。
