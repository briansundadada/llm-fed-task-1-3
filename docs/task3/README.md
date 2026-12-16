# Task 3：DeepSeek 政策偏好学习实验

本部分研究：LLM 能否从政策制定者过去的利率决策中学到其通胀与就业偏好；当文字标签与历史行为一致或冲突时，模型如何改变预测。

## 与 Task 1、Task 2 的关系

Task 1 从美国宏观数据校准失业缺口与产出缺口的关系，筛选出 96 个合成情景，另设中性控制 S000。Task 2 定义 A—E 五种合成政策制定者：通胀与失业系数之比分别为 5、2、1、0.5、0.2；决策按 5 bp 步长取整，限制在 −100 至 100 bp。

Task 3 将上述规则用于模型实验。Task 2 的 Word、划分表、历史表和生成程序现已统一采用 Task 3 冻结材料：48 个训练情景、48 个主测试情景、单独的 S000 控制，以及每类十组历史。旧划分搜索和单组历史方案已移除。

## 两组已完成的实验

| 项目 | 合成情景实验 | 美国历史情景稳健性检验 |
| --- | --- | --- |
| 测试输入 | 48 个主测试情景 + S000 | 75 个完整季度，2007Q1—2025Q3 |
| 历史决策 | 合成政策规则生成的决策 | 沿用相同的合成历史决策 |
| 上下文 | 645 | 645 |
| 有效请求 | 31,605 | 48,375 |
| 回答文件 | 31,625 条尝试记录，含 20 次失败 | 48,375 条有效记录 |
| 正式说明 | [合成实验声明](synthetic_experiment.docx) | [历史情景最终报告](historical_robustness.docx) |
| 结果入口 | [分组 CSV](../../results/task3/synthetic/group_results.csv) | [最终 Excel](../../results/task3/historical/robustness_results.xlsx) |

历史宏观情景来自真实数据，但用于打分的利率决策仍由五种合成政策规则计算。此处并未用真实美联储利率决策作为答案。

每类政策制定者有 10 组历史，长度为 2、5、10、20，同一组采用嵌套前缀。实验有四种条件：

| 条件 | 给模型的信息 |
| --- | --- |
| `label_only` | 只有文字标签 |
| `decisions_only` | 只有过去的决策 |
| `aligned` | 过去的决策 + 一致标签 |
| `conflict` | 过去的决策 + 冲突标签 |

A、B、D、E 各有一个冲突方向，C 有两个方向并分别保留。645 个上下文由 200 个 decisions-only、200 个 aligned、240 个 conflict 和 5 个 label-only 构成。A/C/E 是主分析，B/D 是补充分析。Label-only 的同一预测可以对不同类型打分，不能把这些重复评价视为新的模型调用。

## 如何阅读结果

原报告的主要发现是：更多历史决策通常降低预测误差；一致标签的帮助因类型而异；冲突标签会影响预测，即使有 20 条历史也没有完全消失。预测更准不等于能稳定恢复真实偏好系数。例如历史实验中 Type A 的 Aligned 条件在部分历史长度下没有有效的偏好比率估计。具体结论、数值和解释以原报告及工作簿为准。

推荐阅读顺序：

1. [合成实验声明](synthetic_experiment.docx)：实验条件、prompt、pilot、正式采集和合成测试结果。
2. [历史情景最终报告](historical_robustness.docx)：分布变化、基准、预测误差、偏好恢复、标签影响。
3. [最终工作簿](../../results/task3/historical/robustness_results.xlsx)：17 张表，包含运行覆盖、分组 MAE、偏好估计、标签影响和基准比较。
4. [结果文件说明](../../results/task3/README.md)与[数据字典](../../data/task3/README.md)：对应到逐请求数据及冻结输入。

## 离线运行

在仓库根目录执行。Python 3.9.13 的验证环境见 `requirements-task3.txt`。

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-task3.txt
.venv\Scripts\python.exe scripts/task3/verify_artifacts.py
.venv\Scripts\python.exe scripts/task3/task3.py --responses data/task3/historical/responses.csv
```

完整性核对脚本只用 Python 标准库，也可直接运行 `python scripts/task3/verify_artifacts.py`。它核对原始文件哈希、无损压缩、上下文和请求覆盖、回答与评分的对应关系，以及正式图与 Word 内嵌图片的一致性。

分析输出写入 `outputs/task3/historical/`，包括新的工作簿、CSV、请求 JSONL 和绘图。这些本地输出被 Git 忽略。使用 `--outdir` 可以另选输出位置。省略 `--responses` 时，只准备历史情景、请求和基准分析。

此次离线复现的评分 CSV 与已保存表格一致，17 张工作表在数值容差内一致；48,375 条请求记录及消息逐条一致。正式报告图片保留原始版本，复现绘图的样式可能不同。

## 代码入口

| 文件 | 用途 |
| --- | --- |
| [`task3.py`](../../scripts/task3/task3.py) | 当前历史稳健性分析入口，覆盖全部四种条件 |
| [`task3_teacher_aligned_analysis.py`](../../scripts/task3/task3_teacher_aligned_analysis.py) | 共享政策规则、数据处理和基准函数；仅作为模块供完整入口调用 |
| [`deepseek_runner.py`](../../scripts/task3/deepseek_runner.py) | 显式调用 DeepSeek，可读取 `.jsonl` 或 `.jsonl.gz` |
| [`verify_artifacts.py`](../../scripts/task3/verify_artifacts.py) | 只读检查已归档材料 |
| [`sync_report_figures.py`](../../scripts/task3/sync_report_figures.py) | 从最终 Word 提取五张图片到正式 figures 目录 |

历史分析统一使用 `task3.py` 的完整四条件入口；旧的独立分析入口已移除。合成实验原始采集与汇总程序没有包含在交付文件中；现有材料支持查看和检查其已完成结果，完整可运行的分析入口针对历史稳健性实验。

## 可选：重新采集模型回答

以下命令会调用 API，按服务计费。当前已有完整回答，离线复现不需要这一步。Runner 保留交付版本的模型设置；合成实验声明记录的 `max_tokens=128` 与此历史实验 runner 的 `max_tokens=512` 分别属于不同材料，不将它们改写为相同配置。

在本机设置环境变量 `DEEPSEEK_API_KEY` 后，可运行：

```text
python scripts/task3/deepseek_runner.py --limit 5
python scripts/task3/deepseek_runner.py --all
```

默认读取 `data/task3/design/historical_requests.jsonl.gz`，将新回答写入 `outputs/task3/api/empirical_deepseek_responses.csv`，并跳过该输出文件中已成功的请求。新回答打分时，将此路径传给 `task3.py --responses`。

## 文件保存与版本

Task 2 已按正式 Task 3 材料更新，prompt 的过时状态已清除，历史报告及分布图的产出缺口单位已统一为 %。模型回答、评分 CSV 和 Excel 数值保持不变。两个相同的合成分组结果合并成一个文件；大请求文件使用无损 gzip。原交付代码仅作为历史来源保存在 [archive/original_code](archive/original_code/)，不作为运行入口。

[文件迁移清单](file_manifest.json)记录全部 32 个源文件的原路径、新路径与哈希。[整理验证记录](organization.md)记录具体检查。较早报告和交付包说明保存在 [archive](archive/README.md)，其中的旧路径只作为历史记录。
