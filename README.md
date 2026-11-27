# GridDC 阶段 0：数据中心大负荷并网的刚性与柔性接入容量

在一个标准电网算例上回答一个问题：

> 某条母线最多能接入多大的数据中心？如果数据中心愿意在少数小时推迟一部分任务，又能接入多大？

同一套代码在笔记本和集群上都能运行，只改配置文件，不改程序。
各阶段的工作记录见 `docs/`。

> 本仓库包含两部分：`griddc/` 是阶段 0 的并网容量计算；`gdbench/` 是在其基础上建立的评测集 GridDC-Bench（题目生成、标准答案、独立校验器、错误指纹、判分）。评测集的说明见 `docs/05_probe_tasks_v2.md`。

## 一、方法概要

1. **小时裕度。** 数据中心在某一小时的用电是一个数，所以该小时所有线路限额和发电约束可以合并成一个上限 U(t)：这一小时最多能接多少兆瓦。
2. **刚性容量** = 全年 8736 个 U(t) 中的最小值。
3. **柔性容量** = 一个线性规划：允许在紧张时段推迟一部分任务，之后补算回来，求最大的额定容量。
4. **发电跟随规则**（两种，对比着看）：
   - `proportional`：各电厂按装机容量比例平摊负荷变化。
   - `redispatch`：调度员可以自由安排各电厂出力，只要线路和机组都不越限。
5. **交流修正。** 直流潮流不看电压和无功，结果偏乐观。在若干负荷水平上用二分法找出交流潮流下真正可行的功率，把直流裕度修正为交流裕度，再据此重算两个容量。
6. **交流抽查。** 对最终的用电曲线，在最紧张的若干小时再跑交流潮流确认。
7. **N-1 校核（可选）。** 要求任意一条支路断开后，其余支路仍不越限。做法是用线路开断分布因子，为每一种"单条支路断开"追加一组线性约束，并入小时裕度。

主要假设（都写在 `configs/` 里，可改）：

| 假设 | 当前设定 | 说明 |
|---|---|---|
| 算例 | IEEE RTS-24 | 带线路限额和全年标准负荷曲线 |
| 无功修正 | 按峰值无功下调支路有功限额 | 弥补直流潮流看不到无功 |
| 电压标准 | 0.95 到 1.05 | `ac.check_voltage: false` 可关闭电压检查，只看热稳定 |
| 数据中心功率因数 | 0.98，无额外无功补偿 | 现实中大负荷并网通常要求配无功补偿 |
| N-1 | `n1.enabled` 控制，直流层面 | 事故后限额采用 RTS 各支路的长期事故限额（LTE）；断开后会使电网解列的支路不计入；交流修正和抽查仍只针对正常状态 |
| 数据中心负荷 | 额定值恒定，只有任务层可调 | 热力层、电池层留待扩展 |

柔性模型的参数：`eps` 年度可推迟电量占比，`phi` 可推迟任务占比，`rho` 补算余量，`deadline_h` 最长推迟小时数。

## 二、目录结构

```
configs/        实验配置（算例、参数网格）
docs/           各阶段工作总结
griddc/
  profiles.py   RTS 全年负荷曲线（已核对）
  rts_data.py   RTS 各支路的正常与事故限额
  network.py    载入算例，生成并缓存背景状态
  capacity.py   小时裕度（两种发电规则）、刚性容量、柔性容量
  ac.py         交流修正与交流抽查
  tasks.py      任务展开、单任务执行、结果保存
scripts/
  prepare.py    第 1 步：生成背景状态
  run_one.py    第 2 步：运行单个任务
  collect.py    第 3 步：汇总结果
  run_local.py  本机一次跑完全部任务
slurm/          集群作业脚本
tests/          阶段 0 的自动测试（10 项）
gdbench/        评测集：instance、oracle、verifier、fingerprints、grade、selfcheck、generate、prompts、export、runner（试测循环）、score_runs（试测判分）
bench_tests/    评测集的自动测试（36 项）
bench_out/      生成的 12 道探底题（tasks/ 公开，keys/ 不公开）
```

一个任务 = 一条母线 × 一种发电规则。任务内部遍历全部柔性参数组合，每个组合在结果表里占一行。

## 三、环境安装（笔记本和集群相同）

```bash
conda env create -f environment.yml
conda activate griddc
pytest -q            # 应显示 10 passed
```

## 四、在笔记本上运行

```bash
python scripts/run_local.py --config configs/rts24_base.yaml --jobs 2
python scripts/collect.py   --config configs/rts24_base.yaml
# 结果在 results/rts24_base/summary.csv
```

## 五、在集群上运行（Slurm）

`slurm/*.sbatch` 里已填好本项目所用集群的账户（`hongmeilab`）、分区（`cpuPartition`）和 conda 路径。换集群时改这三处。

```bash
conda activate griddc
bash slurm/submit_all.sh configs/rts24_base.yaml
```

它会依次提交三个作业：生成背景状态、作业阵列（每个任务一个元素）、汇总。
用 `squeue -u $USER` 看进度，日志在 `logs/`。

如果个别任务失败，`collect.py` 会列出缺失的任务编号，可以单独补交：

```bash
sbatch --export=ALL,CONFIG=configs/rts24_base.yaml --array=3,17 slurm/array.sbatch
```

注意：登录节点只用来提交作业，不要在上面直接运行计算。

## 六、换算例、换参数

复制一份配置文件，修改 `name` 和要变的参数，用新文件运行即可。`configs/rts24_thermal.yaml` 就是这样得到的对照实验（关闭电压检查）。常用的改动：

- `network.load_scale` / `network.rating_scale`：把算例"压紧"。
- `network.reserve_margin`：保留发电备用。
- `grid.buses`、`grid.dispatch`：只算指定母线或指定发电规则。
- `grid.eps`、`phi`、`rho`、`deadline_h`：写成列表即可扫描多组参数。
- `ac.correct`：设为 false 则只做直流计算，速度快很多。
- `n1.enabled`：是否加入 N-1 校核。`configs/rts24_n1.yaml` 是开启 N-1 的版本。

## 七、结果表的主要列

| 列 | 含义 |
|---|---|
| `dispatch` | 发电跟随规则 |
| `p_rigid_dc_mw` | 直流潮流下的刚性容量 |
| `rigid_binding_dc` | 卡住直流刚性容量的约束。`A@out(B)` 表示"支路 B 断开后，支路 A 越限" |
| `base_violation` | 不接数据中心时，背景状态是否已经越限 |
| `p_rigid_mw` | 交流修正后的刚性容量（最终值） |
| `ac_derate_pct` | 交流修正把刚性容量下调了百分之几 |
| `p_flex_dc_mw` / `p_flex_mw` | 直流下 / 交流修正后的柔性容量 |
| `gain_dc_pct` / `gain_pct` | 柔性比刚性多出的百分比 |
| `hours_deferred` | 全年发生任务推迟的小时数 |
| `deferred_share_pct` | 实际推迟的电量占全年用电的比例 |
| `eps_needed_pct` | 不限预算时，达到最大容量所需推迟的电量占比 |
| `rigid_ac_ok` / `flex_ac_ok` | 最终结果的交流抽查是否通过 |
| `*_ac_max_line_pct`、`*_ac_vm_min` | 抽查中的最大线路负载率、最低电压 |

各负荷水平上直流裕度和交流裕度的明细，保存在每个任务的 json 文件里（`ac_levels_*`）。

## 八、已知局限

- N-1 只在直流层面考虑，事故后的电压和交流潮流没有校核。
- 该算例的无功模型比较粗（部分机组被转成了不带电压控制的固定出力，交流潮流也没有强制机组无功限额），电压相关的结论只能看趋势。
- `redispatch` 规则不考虑机组最小出力和启停。
- 截止时间用"积压电量上限"近似，没有逐个任务跟踪。
- 交流修正在有限个负荷水平上求解再插值，留了 2% 余量；最终以交流抽查为准。
