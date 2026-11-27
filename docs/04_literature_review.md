# 文献对照表：大负荷柔性并网与电力系统智能体评测

日期：2026-11-27
范围：16 篇（15 篇 arXiv 论文加杜克大学报告），均已读原文。

## 一、容量与并网分析类（13 篇）

| # | 论文 | 作者与单位 | 网络模型 | N-1 | 电压/交流 | 是否求可接入容量 | 灵活性怎么建模 | 算例 | 主要数字 |
|---|---|---|---|---|---|---|---|---|---|
| 1 | Rethinking Load Growth（2025-02，NI R 25-01） | Norris, Profeta, Patino-Echeverri, Cowie-Haskell；杜克大学 | 无，22 个平衡区各自的总量 | 无 | 无 | 系统级裕度 | 年度削减率 | 美国 22 个平衡区 | 削减 0.25%、0.5%、1% 分别可容纳 76、98、126 GW |
| 2 | Flexibility-Aware Framework for Efficient Planner-Initiated Siting of Data Center（2605.14714；已发表于 Nature Communications 2026） | Kim, Dong（Texas A&M）；Le Xie（哈佛） | 直流 | 有，筛选式 | 无，列为后续工作 | 否，只判断固定规模能否通过 | 刚性、暂停、转移三种标准模式 | 得州 2000 节点合成电网，全年 | 合格站点增加 9% 到 17%（1 GW）、19% 到 21%（2 GW） |
| 3 | N-1 Security constrained Hosting Capacity Assessment for Ultra Large-scale Data Center with Workload Flexibility（2611.24493） | Wu, Ren, Wang, Wei Sun；爱丁堡大学 | 直流 | 有，开断分布因子，预防性；只取一个区域内 38 条支路 | 无 | 是，但只算了 2 条母线 | 批处理任务在 K 小时内推迟，占比 20%，受服务器容量限制 | IEEE 118，1464 小时 | 推迟 6 小时使 N-1 下容量增加 24.5%（母线 92）、18.4%（母线 77）；4 小时窗口已拿到其中 90.9% |
| 4 | Priority-Aware Firm and Flexible Capacity Quantification for Large-Load Interconnection（2611.13673） | Li, Fang, Chen（达特茅斯）；Junjie Qin（Purdue） | 直流 | 无 | 无 | 是，多母线联合求刚性与多档柔性容量 | 多档服务质量，机会约束，优先级削减 | PJM 5 节点；RTS 73 节点 | 多档柔性使总容量比纯刚性多 45.0% |
| 5 | Risk-Aware Allocation of Transmission Capacity for Large Loads（2604.08854） | Li, Fang, Chen；达特茅斯 | 直流 | 无，用负荷场景表示风险 | 无 | 是，刚性加风险型柔性，并用拍卖分配 | 接受一定中断概率 | IEEE 73 节点 | 1% 风险下总容量增加 44.3% |
| 6 | Siting and Curtailment Depth Limit the Grid Headroom Available to New Large Loads（2611.00462） | Johnson, Blanford（EPRI）；Bistline | 16 个区域，区域内无网络 | 无 | 无 | 系统级裕度 | 高价需求响应 | 美国，2024 年 | 50 GW 以内削减量低于 0.1%，但多数区域某一小时需削减九成以上 |
| 7 | Shift or curtail?（2608.19622） | Khanal 等；约翰斯·霍普金斯（Dvorkin 组）等 | 分区的容量扩展模型 | 无 | 无 | 否，看系统成本 | 刚性、可转移、可中断三档 | PJM 与韩国 | PJM 总成本降 6%（2028）、19%（2038） |
| 8 | Grid Integration of Gigawatt-Scale AI Data Centers under Connect-and-Manage（2605.14109） | Xin Lu, Qianwen Xu | 直流 | 无，列为后续工作 | 无 | 否，容量固定 1100 MW | 三类任务加储能，强化学习 | IEEE 39 | 削减率从 9.1% 降到 2.8% |
| 9 | Job-Level Workload Allocation for Data Centers Under Flexible Interconnections（2611.19073） | Mishra, Omidi, Almassalkhi；佛蒙特大学 | 无，只有并网点功率上限 | 无 | 无 | 否 | 逐个任务，按价值分配功率 | 100 MW，一年 | 补算的电量略多于被削减的电量；自备电源和储能大幅降低成本 |
| 10 | Unlocking AI Data Center Interconnection Capacity Through Coordinated Grid and Data Center Flexibility（2610.05502） | Fatima, Xingpeng Li；休斯敦大学 | 配电网，二阶锥，交流复核 | 无 | 有 | 是，单个母线 | 任务转移加 UPS，另有电网侧重构和降压 | 116 节点配电网 | 电网侧措施贡献约 43% 到 45%，数据中心自身只贡献 2% 到 5% |
| 11 | Grid Operational Benefit Analysis of Data Center Spatial Flexibility（2511.08759） | Wan, Fang, Xingpeng Li；休斯敦大学 | 直流最优潮流 | 仅发电机备用 | 无 | 否 | 数据中心之间转移算力 | IEEE 73 节点 | 消除线路越限，弃光减少 41% 到 61% |
| 12 | Risk-Aware Hosting Capacity Analysis for Flexible Load Interconnection in Distribution Networks（2604.20185） | Sarker, Dahlin | 配电馈线剩余容量 | 无 | 无 | 是 | 削减，CVaR 控制尾部风险，限制干预次数 | 配电 | 少数几次干预即可显著提高容量；代码开源 |
| 13 | Hosting Capacity Assessment of Data Centers with Voltage Ride-Through Capability in Power Systems（2609.03030） | Ren, Wei Sun（爱丁堡）；Fei Teng（帝国理工） | 稳态加动态仿真 | 故障穿越 | 有，电压灵敏度加电压穿越 | 是，多母线 | 无任务灵活性，考虑 UPS 变流器容量 | IEEE 118 | 只做稳态规划会高估容量 |

## 二、智能体与评测集类（3 篇）

| # | 论文 | 作者与单位 | 内容 | 是否涉及大负荷并网 | 是否涉及柔性并网 | 主要结果 |
|---|---|---|---|---|---|---|
| 14 | Power Systems Agent Benchmark（2606.20950） | Trashchenkov | 八个领域 41 类任务，答案由确定性程序重算核对 | 否 | 否 | 评测用简化替代计算，不调用真实仿真器；最强智能体已接近满分 |
| 15 | Grid-Mind（2602.20683） | Shamseldein；艾因夏姆斯大学 | 并网影响评估智能体，接 pandapower 等四种仿真器 | 是，数据中心按负荷处理 | 否 | 有二分搜索求最大可接入容量的工具；118 节点 50 个场景，工具选择准确率 84% |
| 16 | Grid Agents（2611.03534） | Huang, Kapoor, Louise；Grid Agents 公司 | 法规知识库加电力研究智能体 | 部分 | 否，作者明确说明 | 在 8 个已有评测集的 519 个任务上得分 99.9% |

## 三、我们阶段 0 的工作放在其中的位置

阶段 0 做了：全部母线、全年 8736 小时、两种发电规则对比、全部支路的 N-1、交流修正、带补算余量和年度预算的柔性模型。

逐项对照：

| 我们做的 | 已有论文 |
|---|---|
| 带网络约束的刚性与柔性容量 | 第 4、5 篇，结论量级相同（增加四成多） |
| N-1 下的柔性容量，及 N-1 如何改变灵活性的价值 | 第 3 篇，结论一致 |
| 推迟的任务要补回来，补算受算力限制 | 第 3、9 篇 |
| 只看削减电量不够，要看削减深度 | 第 6 篇 |
| 低电压一侧电压先于线路成为约束 | 第 13 篇做了电压，但不含任务灵活性 |
| 发电规则对结果影响很大 | 未见专门讨论，各篇各用一种假设 |

结论：阶段 0 的每一项单独看都有人做过，合在一起是一次完整的复现，不构成新贡献。它的价值在于代码和判断力。

## 四、核对后仍然存在的空白

1. **面向柔性并网的智能体评测集。** 三篇智能体论文都不涉及柔性并网，其中一篇明确说明。通用任务上最强智能体已接近满分，现有评测集区分度不足。这是 16 篇里最清楚的空白。
2. **N-1、任务灵活性、电压三者同时考虑。** 第 3 篇有前两者，第 13 篇有电压，没有一篇三者都有。空白存在，但属于增量。
3. **用安全域方法求可接入域。** 16 篇都是逐场景优化，没有用解析边界的。
4. **中国电网场景。** 第 7 篇做了美国与韩国的对比，没有涉及中国。

## 五、值得注意的研究者

| 研究者 | 单位 | 相关工作 |
|---|---|---|
| Junjie Qin | Purdue 电气与计算机工程学院 | 第 4 篇合作者；另有配电网柔性并网的论文（HICSS 2026） |
| Wei Sun | 爱丁堡大学 | 第 3、13 篇，同时做 N-1 和电压 |
| Le Xie | 哈佛 | 第 2 篇，已发表在 Nature Communications |
| Cong Chen | 达特茅斯 | 第 4、5 篇 |
| Xingpeng Li | 休斯敦大学 | 第 10、11 篇 |
| Mads Almassalkhi | 佛蒙特大学 | 第 9 篇，任务级建模 |
| Yury Dvorkin | 约翰斯·霍普金斯 | 第 7 篇，跨国对比 |
| Tyler Norris | 杜克大学 | 第 1 篇，方向的起点 |

## 六、建议

1. 不再往容量分析的深处做。
2. 把阶段 0 的代码用作评测集的出题器和标准答案生成器，回到 GridDC-Bench 最初的设想。题型可以直接取自上面这些论文各自解决的问题：刚性容量、带推迟窗口的柔性容量、N-1 下的容量、多档柔性容量、卡住容量的约束是哪一条。
3. 评测集的核对方式要用真实仿真器重算，避免第 14 篇那种简化替代计算的问题。
4. 尽早与同校的 Junjie Qin 教授取得联系。
